import eel
import math
import heapq
import pandas as pd
import os
import random
from collections import defaultdict
import folium

# Imports ML
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

# --- CONSTANTES ---
eel.init('web')
VELOCIDADE_CRUZEIRO_KMH = 850
TEMPO_ESCALA_H = 3
DB_LOG = 'database/route_log.csv'
DB_CUSTOM = 'database/custom_routes.txt'

# --- CLASSE 1: GERENCIADOR DE DADOS E GRAFO (OOP) ---
class AeroNet:
    def __init__(self):
        self.airports = {}   # {id: (lat, lon, name, iata)}
        self.iata_map = {}   # {IATA: id}
        self.base_graph = defaultdict(dict) # Grafo original (distâncias reais)
        self.active_graph = defaultdict(dict) # Grafo ativo (pode ter pesos randomizados)
        self.ml_model = None
        
        self._load_data()
        self._train_model()

    def _haversine(self, lat1, lon1, lat2, lon2):
        R = 6371.0
        a = math.sin(math.radians(lat2-lat1)/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(math.radians(lon2-lon1)/2)**2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    def _load_data(self):
        print("--- ✈️ AeroNet: Inicializando Sistemas ---")
        # 1. Aeroportos
        try:
            cols = [0, 1, 2, 3, 4, 6, 7]
            df = pd.read_csv('database/airports.dat', header=None, usecols=cols, encoding='utf-8')
            for _, row in df.iterrows():
                try:
                    aid, iata = int(row[0]), str(row[4]).upper()
                    if iata != '\\N':
                        self.airports[aid] = (float(row[6]), float(row[7]), row[1], iata)
                        self.iata_map[iata] = aid
                except: continue
        except Exception as e: print(f"Erro Database: {e}")

        # 2. Rotas
        try:
            df_r = pd.read_csv('database/routes.dat', header=None, usecols=[3, 5], encoding='utf-8')
            count = 0
            for _, row in df_r.iterrows():
                try:
                    s, d = int(row[3]), int(row[5])
                    if s in self.airports and d in self.airports:
                        p1, p2 = self.airports[s], self.airports[d]
                        dist = self._haversine(p1[0], p1[1], p2[0], p2[1])
                        if dist > 0:
                            self.base_graph[s][d] = dist
                            count += 1
                except: continue
            print(f"Grafo montado com {count} conexões.")
        except: pass
        
        # Inicializa o grafo ativo como uma cópia limpa do base
        self.reset_weights()

    def _train_model(self):
        if os.path.exists(DB_LOG):
            try:
                df = pd.read_csv(DB_LOG).drop_duplicates(subset=['Route_IATA']).dropna()
                if len(df) > 5:
                    X = df[['Origin_Lat', 'Origin_Lon', 'Dest_Lat', 'Dest_Lon', 'Num_Stops']]
                    y = df['Total_Distance_km']
                    self.ml_model = RandomForestRegressor(n_estimators=50).fit(X, y)
                    print("🤖 ML Treinado.")
            except: pass

    def reset_weights(self):
        """Restaura os pesos originais (distância real)."""
        self.active_graph = defaultdict(dict)
        for u, neighbors in self.base_graph.items():
            for v, w in neighbors.items():
                self.active_graph[u][v] = w

    def randomize_weather(self):
        """
        REQUISITO ACADÊMICO: Randomização de Pesos.
        Simula turbulência/ventos que alteram o 'custo' das rotas aleatoriamente.
        """
        print("⚠️ ALERTA METEOROLÓGICO: Aplicando randomização nos pesos...")
        self.active_graph = defaultdict(dict)
        for u, neighbors in self.base_graph.items():
            for v, w in neighbors.items():
                # Fator de caos entre 0.9 (vento a favor) e 2.0 (tempestade severa)
                chaos_factor = random.uniform(0.9, 2.0)
                self.active_graph[u][v] = w * chaos_factor

# --- CLASSE 2: COMPUTADOR DE VOO (Lógica Dijkstra) ---
class FlightComputer:
    def __init__(self, network: AeroNet):
        self.net = network

    def run_dijkstra(self, start_id, end_id, forbidden_nodes=None, forbidden_edges=None):
        """Implementação Manual do Dijkstra (Requisito Acadêmico)."""
        forbidden_nodes = forbidden_nodes or set()
        forbidden_edges = forbidden_edges or set()
        
        # Inicialização
        distances = {node: float('inf') for node in self.net.airports}
        distances[start_id] = 0
        previous = {node: None for node in self.net.airports}
        pq = [(0, start_id)] # Priority Queue (Min-Heap)
        
        while pq:
            d, u = heapq.heappop(pq)
            
            # Otimizações e Bloqueios
            if u in forbidden_nodes and u != end_id: continue
            if d > distances[u]: continue
            if u == end_id: break # Chegamos
            
            if u in self.net.active_graph:
                for v, weight in self.net.active_graph[u].items():
                    if v in forbidden_nodes and v != end_id: continue
                    if (u, v) in forbidden_edges: continue
                    
                    new_dist = d + weight
                    if new_dist < distances[v]:
                        distances[v] = new_dist
                        previous[v] = u
                        heapq.heappush(pq, (new_dist, v))
        
        # Reconstrução do Caminho
        path = []
        curr = end_id
        while curr is not None:
            path.append(curr)
            curr = previous.get(curr)
            if curr is None and path[-1] != start_id: return float('inf'), [] # Caminho quebrado
            
        if not path or path[-1] != start_id: return float('inf'), []
        return distances[end_id], path[::-1]

    def format_route(self, r_ids, dist, rank, type_str):
        if not r_ids: return None
        stops = len(r_ids) - 2 if len(r_ids) >= 2 else 0
        time_h = (dist / VELOCIDADE_CRUZEIRO_KMH) + (stops * TEMPO_ESCALA_H)
        
        iata_path = " ➝ ".join([self.net.airports[i][3] for i in r_ids])
        
        return {
            "Route_Rank": rank,
            "Route_Type": type_str,
            "Total_Distance_km": round(dist, 2),
            "Total_Time_fmt": f"{int(time_h)}h {int((time_h%1)*60)}m",
            "Num_Stops": stops,
            "Route_IATA": iata_path,
            "Route_IDs": "->".join(map(str, r_ids))
        }

# --- INSTANCIAÇÃO DO SISTEMA ---
system_net = AeroNet()
flight_cpu = FlightComputer(system_net)

# --- INTERFACE EEL ---
@eel.expose
def request_route(origin_iata, dest_iata, randomize_mode=False):
    origin_iata = origin_iata.upper().strip()
    dest_iata = dest_iata.upper().strip()
    
    # 1. Validação
    if origin_iata not in system_net.iata_map or dest_iata not in system_net.iata_map:
        return {"status": "error", "msg": "Aeroporto não encontrado."}
    
    oid = system_net.iata_map[origin_iata]
    did = system_net.iata_map[dest_iata]
    
    # 2. Modo Caos (Randomização)
    if randomize_mode:
        system_net.randomize_weather()
    else:
        system_net.reset_weights()

    routes_found = []
    
    # 3. Rota Principal (A Melhor)
    d1, p1 = flight_cpu.run_dijkstra(oid, did)
    if p1:
        routes_found.append(flight_cpu.format_route(p1, d1, 1, "Rota Ideal (MVP)"))

        # 4. Rotas Alternativas ("Aviões Fakes/Sabotagem")
        # Gera sabotagem nas arestas da rota principal
        attempts = 0
        for i in range(len(p1) - 1):
            if attempts >= 4: break
            edge_ban = {(p1[i], p1[i+1])}
            
            d_alt, p_alt = flight_cpu.run_dijkstra(oid, did, forbidden_edges=edge_ban)
            if p_alt:
                r_data = flight_cpu.format_route(p_alt, d_alt, attempts+2, f"Alternativa {attempts+1}")
                # Evita duplicatas visuais
                if r_data['Route_IATA'] not in [r['Route_IATA'] for r in routes_found]:
                    routes_found.append(r_data)
                    attempts += 1
    
    if not routes_found:
        return {"status": "error", "msg": "Sem rota possível."}

    # 5. Gerar Mapa
    start_coords = system_net.airports[oid][:2]
    m = folium.Map(location=start_coords, zoom_start=3, tiles="CartoDB darkmatter")
    
    colors = ['cyan', '#ff00ff', 'yellow', 'orange', 'white']
    for i, r in reversed(list(enumerate(routes_found))):
        ids = [int(x) for x in r['Route_IDs'].split('->')]
        coords = [system_net.airports[x][:2] for x in ids]
        
        folium.PolyLine(
            coords, color=colors[i%5], weight=4 if i==0 else 2, opacity=0.8,
            tooltip=f"{r['Route_Type']} ({r['Total_Distance_km']} km)"
        ).add_to(m)
        
        if i == 0: # Pinos apenas na rota principal
            folium.Marker(coords[0], icon=folium.Icon(color='green', icon='plane'), popup="ORIGEM").add_to(m)
            folium.Marker(coords[-1], icon=folium.Icon(color='red', icon='flag'), popup="DESTINO").add_to(m)

    m.save('web/map.html')
    
    # ML Prediction (Extra Personality)
    ml_msg = "IA Indisponível"
    if system_net.ml_model:
        try:
            feat = [system_net.airports[oid][0], system_net.airports[oid][1], 
                    system_net.airports[did][0], system_net.airports[did][1], 1]
            pred = system_net.ml_model.predict([feat])[0]
            ml_msg = f"IA Estima: {pred:.0f} km (1 escala)"
        except: pass

    return {"status": "success", "routes": routes_found, "ml": ml_msg, "map_url": "map.html"}

if __name__ == "__main__":
    eel.start('index.html', size=(1200, 800))