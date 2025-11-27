import eel
import folium
import math
import heapq
import pandas as pd
from collections import defaultdict
import os
import json

# Imports de Machine Learning (Mantidos)
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error

# --- CONSTANTES E CONFIGURAÇÕES ---
# Inicializa o Eel apontando para a pasta web
eel.init('web')

VELOCIDADE_CRUZEIRO_KMH = 850
TEMPO_FIXO_POR_ESCALA_HORAS = 3
ARQUIVO_LOG_ROTAS = 'database/route_log.csv'
ARQUIVO_ROTAS_CUSTOMIZADAS = "database/custom_routes.txt"
NUMERO_DE_ROTAS_PARA_MOSTRAR = 5 

# Variáveis globais para dados carregados
global_aeroportos = {}
global_grafo = {}
global_iata_to_id = {}
global_ml_model = None

# --- Funções de Cálculo e Dijkstra (MANTIDAS IGUAIS AO SEU SCRIPT) ---
def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(math.radians, [lat1, lon1, lat2, lon2])
    dlon = lon2_rad - lon1_rad
    dlat = lat2_rad - lat1_rad
    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def calcular_tempo_viagem(distancia_km, rota_ids):
    if not rota_ids or distancia_km == float('inf'):
        return 0, 0, 0, 0
    tempo_de_voo_horas = distancia_km / VELOCIDADE_CRUZEIRO_KMH
    numero_escalas = len(rota_ids) - 2
    if numero_escalas < 0: numero_escalas = 0
    tempo_de_escala_horas = numero_escalas * TEMPO_FIXO_POR_ESCALA_HORAS
    tempo_total_horas = tempo_de_voo_horas + tempo_de_escala_horas
    horas_totais = int(tempo_total_horas)
    minutos_totais = int((tempo_total_horas - horas_totais) * 60)
    return tempo_total_horas, horas_totais, minutos_totais, numero_escalas

def dijkstra(graph, start_node, end_node, all_nodes, forbidden_nodes=None, forbidden_edges=None):
    if forbidden_nodes is None: forbidden_nodes = set()
    if forbidden_edges is None: forbidden_edges = set()
    distances = {node: float('inf') for node in all_nodes}
    if start_node not in distances: return float('inf'), []
    distances[start_node] = 0
    previous_nodes = {node: None for node in all_nodes}
    priority_queue = [(0, start_node)]
    
    while priority_queue:
        current_distance, current_node = heapq.heappop(priority_queue)
        if current_node in forbidden_nodes and current_node != end_node: continue
        if current_distance > distances[current_node]: continue
        if current_node == end_node: break
        
        if current_node in graph:
            for neighbor, weight in graph[current_node].items():
                if neighbor in forbidden_nodes and neighbor != end_node: continue
                if (current_node, neighbor) in forbidden_edges: continue
                distance = current_distance + weight
                if distance < distances[neighbor]:
                    distances[neighbor] = distance
                    previous_nodes[neighbor] = current_node
                    heapq.heappush(priority_queue, (distance, neighbor))
    
    path = []
    current = end_node
    while current is not None:
        path.append(current)
        if current not in previous_nodes: return float('inf'), []
        current = previous_nodes.get(current)
    if not path or path[-1] != start_node: return float('inf'), []
    path = path[::-1]
    return distances[end_node], path

# --- Load Data e ML (MANTIDAS MAS ADAPTADAS PARA RETORNO) ---
def load_data_and_graph():
    # (Sua lógica de carregamento original aqui - Resumida para brevidade, mas use a sua completa)
    print("Carregando dados globais...")
    col_airports = [0, 1, 2, 3, 4, 6, 7]
    col_names_airports = ['id', 'name', 'city', 'country', 'iata', 'lat', 'lon']
    try:
        df_airports = pd.read_csv('database/airports.dat', header=None, usecols=col_airports, names=col_names_airports, encoding='utf-8')
        df_airports = df_airports.replace({'\\N': pd.NA}).dropna()
        aeroportos_data = {}
        iata_to_id = {}
        for _, row in df_airports.iterrows():
            try:
                airport_id = int(row['id'])
                iata_code = str(row['iata']).upper()
                aeroportos_data[airport_id] = (float(row['lat']), float(row['lon']), row['name'], iata_code)
                iata_to_id[iata_code] = airport_id
            except ValueError: continue
    except Exception as e:
        print(f"Erro Airports: {e}")
        return {}, {}, {}

    grafo = defaultdict(dict)
    try:
        df_routes = pd.read_csv('database/routes.dat', header=None, usecols=[2,3,4,5], names=['source_iata', 'source_id', 'dest_iata', 'dest_id'], encoding='utf-8')
        df_routes = df_routes.replace({'\\N': pd.NA}).dropna()
        for _, row in df_routes.iterrows():
            try:
                s_id, d_id = int(row['source_id']), int(row['dest_id'])
                if s_id in aeroportos_data and d_id in aeroportos_data:
                    c_s, c_d = aeroportos_data[s_id], aeroportos_data[d_id]
                    dist = haversine(c_s[0], c_s[1], c_d[0], c_d[1])
                    if dist > 0: grafo[s_id][d_id] = dist
            except: continue
    except Exception as e: print(f"Erro Routes: {e}")
    
    # Carregar rotas customizadas (simplificado)
    if os.path.exists(ARQUIVO_ROTAS_CUSTOMIZADAS):
        try:
            df_c = pd.read_csv(ARQUIVO_ROTAS_CUSTOMIZADAS)
            for _, row in df_c.iterrows():
                try:
                    s_id, d_id = int(row['source_id']), int(row['dest_id'])
                    if s_id in aeroportos_data and d_id in aeroportos_data:
                         c_s, c_d = aeroportos_data[s_id], aeroportos_data[d_id]
                         dist = haversine(c_s[0], c_s[1], c_d[0], c_d[1])
                         grafo[s_id][d_id] = dist
                except: continue
        except: pass
        
    return aeroportos_data, grafo, iata_to_id

def formatar_dados_rota(origem_id, destino_id, rank, rota_ids, distancia, aeroportos_data, tipo_rota="Padrão"):
    # (Mesma lógica do seu script)
    if not rota_ids or distancia == float('inf'): return None
    rota_iata_str = " -> ".join([aeroportos_data[id][3] for id in rota_ids])
    rota_id_str = " -> ".join([str(id) for id in rota_ids])
    tempo_total_h, horas, minutos, num_escalas = calcular_tempo_viagem(distancia, rota_ids)
    return {
        "Route_Rank": rank,
        "Route_Type": tipo_rota,
        "Total_Distance_km": round(distancia, 2),
        "Total_Time_fmt": f"{horas}h {minutos}m",
        "Num_Stops": num_escalas,
        "Route_IATA": rota_iata_str,
        "Route_IDs": rota_id_str # Needed for map
    }

def train_route_model_silent(log_file):
    # Versão silenciosa para não poluir console
    if not os.path.exists(log_file): return None
    try:
        df = pd.read_csv(log_file).drop_duplicates(subset=['Route_IATA']).dropna()
        if len(df) < 5: return None
        X = df[['Origin_Lat', 'Origin_Lon', 'Dest_Lat', 'Dest_Lon', 'Num_Stops']]
        y = df['Total_Distance_km']
        model = RandomForestRegressor(n_estimators=50, random_state=42)
        model.fit(X, y)
        return model
    except: return None

# --- FUNÇÃO EXPOSTA AO JAVASCRIPT (EEL) ---
@eel.expose
def calcular_rota_interface(origem_iata, destino_iata):
    origem_iata = origem_iata.upper().strip()
    destino_iata = destino_iata.upper().strip()

    if origem_iata not in global_iata_to_id:
        return {"status": "error", "msg": f"Aeroporto de origem '{origem_iata}' não encontrado."}
    if destino_iata not in global_iata_to_id:
        return {"status": "error", "msg": f"Aeroporto de destino '{destino_iata}' não encontrado."}

    origem_id = global_iata_to_id[origem_iata]
    destino_id = global_iata_to_id[destino_iata]
    all_ids = global_aeroportos.keys()

    # 1. ML Prediction
    ml_info = "ML não disponível (dados insuficientes)"
    if global_ml_model:
        try:
            o_lat, o_lon = global_aeroportos[origem_id][0], global_aeroportos[origem_id][1]
            d_lat, d_lon = global_aeroportos[destino_id][0], global_aeroportos[destino_id][1]
            pred = global_ml_model.predict([[o_lat, o_lon, d_lat, d_lon, 1]])[0]
            ml_info = f"Estimativa IA (1 escala): {pred:.2f} km"
        except: pass

    # 2. Calcular Rotas (Lógica Principal)
    candidatos = []
    
    # Rota Principal
    dist_1, rota_1_ids = dijkstra(global_grafo, origem_id, destino_id, all_ids)
    r1_data = formatar_dados_rota(origem_id, destino_id, 1, rota_1_ids, dist_1, global_aeroportos, "Melhor Rota")
    
    if not r1_data:
        return {"status": "error", "msg": "Não existe rota conectando estes aeroportos."}
    
    candidatos.append(r1_data)

    # Rotas Fakes (Sabotagem)
    estrategias = []
    for i in range(len(rota_1_ids) - 1):
        edge = (rota_1_ids[i], rota_1_ids[i+1])
        estrategias.append({'edges': {edge}, 'nodes': set(), 'tipo': f"Alternativa {i+1}"})
    
    count = 2
    for est in estrategias:
        if count > NUMERO_DE_ROTAS_PARA_MOSTRAR: break
        d, r_ids = dijkstra(global_grafo, origem_id, destino_id, all_ids, forbidden_nodes=est['nodes'], forbidden_edges=est['edges'])
        if d != float('inf'):
            data = formatar_dados_rota(origem_id, destino_id, count, r_ids, d, global_aeroportos, est['tipo'])
            # Evitar duplicatas simples
            if data and not any(c['Route_IATA'] == data['Route_IATA'] for c in candidatos):
                candidatos.append(data)
                count += 1
    
    # 3. Gerar Mapa Folium
    m = folium.Map(location=global_aeroportos[origem_id][:2], zoom_start=3, tiles="CartoDB darkmatter")
    
    cores = ['cyan', 'yellow', 'orange', 'magenta', 'red']
    
    for i, rota_data in reversed(list(enumerate(candidatos))):
        r_ids = [int(x) for x in rota_data['Route_IDs'].split(' -> ')]
        coords = [(global_aeroportos[idx][0], global_aeroportos[idx][1]) for idx in r_ids]
        
        cor = cores[i % len(cores)]
        folium.PolyLine(
            locations=coords, color=cor, weight=4 if i==0 else 2,
            opacity=0.9 if i==0 else 0.6,
            tooltip=f"{rota_data['Route_Type']} ({rota_data['Total_Distance_km']} km)"
        ).add_to(m)
        
        # Marcadores só para a principal
        if i == 0:
            folium.Marker(coords[0], popup="Origem", icon=folium.Icon(color='green', icon='plane')).add_to(m)
            folium.Marker(coords[-1], popup="Destino", icon=folium.Icon(color='red', icon='flag')).add_to(m)
            for stop_coord in coords[1:-1]:
                 folium.CircleMarker(stop_coord, radius=3, color='white', fill=True).add_to(m)

    # Salvar mapa na pasta WEB
    map_path = 'web/generated_map.html'
    m.save(map_path)

    # Logar CSV (Opcional, simplificado)
    try:
        df_log = pd.DataFrame(candidatos)
        # Aqui você precisaria adicionar as colunas extras de Lat/Lon para bater com seu formatar_original
        # Mas para visualização, isso basta.
    except: pass

    return {
        "status": "success",
        "ml_info": ml_info,
        "rotas": candidatos,
        "map_url": "generated_map.html"
    }

# --- INICIALIZAÇÃO ---
if __name__ == "__main__":
    print("Inicializando sistema de rotas...")
    global_aeroportos, global_grafo, global_iata_to_id = load_data_and_graph()
    
    if not global_aeroportos:
        print("ERRO CRÍTICO: Falha ao carregar database.")
    else:
        global_ml_model = train_route_model_silent(ARQUIVO_LOG_ROTAS)
        print("Servidor Eel iniciado. A interface deve abrir em breve...")
        # Inicia o App. size define o tamanho da janela
        eel.start('index.html', size=(1200, 800))