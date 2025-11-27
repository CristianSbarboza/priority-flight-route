import folium
import math
import heapq
import pandas as pd
from collections import defaultdict
import os

# Imports de Machine Learning
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error

# --- CONSTANTES ---
VELOCIDADE_CRUZEIRO_KMH = 850
TEMPO_FIXO_POR_ESCALA_HORAS = 3
ARQUIVO_LOG_ROTAS = 'database/route_log.csv'
ARQUIVO_ROTAS_CUSTOMIZADAS = "database/custom_routes.txt"
NUMERO_DE_ROTAS_PARA_MOSTRAR = 5 # 1 Rota Real + 4 "Aviões Fakes"

# --- Funções de Cálculo (sem alteração) ---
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

# --- Função Dijkstra (sem alteração) ---
def dijkstra(graph, start_node, end_node, all_nodes, forbidden_nodes=None, forbidden_edges=None):
    if forbidden_nodes is None: forbidden_nodes = set()
    if forbidden_edges is None: forbidden_edges = set()
    distances = {node: float('inf') for node in all_nodes}
    if start_node not in distances: return float('inf'), []
    distances[start_node] = 0
    previous_nodes = {node: None for node in all_nodes}
    priority_queue = [(0, start_node)]
    nodes_processed = 0
    while priority_queue:
        current_distance, current_node = heapq.heappop(priority_queue)
        nodes_processed += 1
        if current_node in forbidden_nodes and current_node != end_node: continue
        if current_distance > distances[current_node]: continue
        if current_node == end_node:
            print(f"(Dijkstra processou {nodes_processed} nós para a rota)")
            break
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

# --- Carregamento de Dados (sem alteração) ---
def load_data_and_graph():
    print("Carregando dados globais de voos...")
    col_airports = [0, 1, 2, 3, 4, 6, 7]
    col_names_airports = ['id', 'name', 'city', 'country', 'iata', 'lat', 'lon']
    col_routes = [2, 3, 4, 5]
    col_names_routes = ['source_iata', 'source_id', 'dest_iata', 'dest_id']
    try:
        df_airports = pd.read_csv('database/airports.dat', header=None, usecols=col_airports, names=col_names_airports, encoding='utf-8')
        df_airports = df_airports.replace({'\\N': pd.NA}).dropna()
        aeroportos_data = {}
        iata_to_id = {}
        for _, row in df_airports.iterrows():
            try:
                airport_id = int(row['id'])
                iata_code = row['iata']
                aeroportos_data[airport_id] = (float(row['lat']), float(row['lon']), row['name'], iata_code)
                iata_to_id[iata_code] = airport_id
            except ValueError: continue
    except FileNotFoundError:
        print("Erro: Arquivo 'airports.dat' não encontrado.")
        return None, None, None
    grafo = defaultdict(dict)
    try:
        df_routes = pd.read_csv('database/routes.dat', header=None, usecols=col_routes, names=col_names_routes, encoding='utf-8')
        df_routes = df_routes.replace({'\\N': pd.NA}).dropna()
        for _, row in df_routes.iterrows():
            try:
                source_id = int(row['source_id'])
                dest_id = int(row['dest_id'])
                if source_id in aeroportos_data and dest_id in aeroportos_data:
                    coords_source = aeroportos_data[source_id]
                    coords_dest = aeroportos_data[dest_id]
                    dist = haversine(coords_source[0], coords_source[1], coords_dest[0], coords_dest[1])
                    if dist > 0:
                        grafo[source_id][dest_id] = dist
            except ValueError: continue
    except FileNotFoundError:
        print("Erro: Arquivo 'routes.dat' não encontrado.")
        return None, None, None
    print(f"Dados de 'routes.dat' carregados. {len(df_routes)} rotas processadas.")
    if os.path.exists(ARQUIVO_ROTAS_CUSTOMIZADAS):
        try:
            print(f"Carregando rotas customizadas de '{ARQUIVO_ROTAS_CUSTOMIZADAS}'...")
            df_custom_routes = pd.read_csv(ARQUIVO_ROTAS_CUSTOMIZADAS)
            df_custom_routes = df_custom_routes.replace({'\\N': pd.NA}).dropna()
            count_custom = 0
            for _, row in df_custom_routes.iterrows():
                try:
                    source_id = int(row['source_id'])
                    dest_id = int(row['dest_id'])
                    if source_id in aeroportos_data and dest_id in aeroportos_data:
                        if dest_id not in grafo[source_id]:
                            coords_source = aeroportos_data[source_id]
                            coords_dest = aeroportos_data[dest_id]
                            dist = haversine(coords_source[0], coords_source[1], coords_dest[0], coords_dest[1])
                            if dist > 0:
                                grafo[source_id][dest_id] = dist
                                count_custom += 1
                except ValueError: continue
            print(f"{count_custom} novas rotas customizadas foram adicionadas ao grafo.")
        except Exception as e:
            print(f"Erro ao ler '{ARQUIVO_ROTAS_CUSTOMIZADAS}': {e}")
    print(f"Dados carregados! {len(aeroportos_data)} aeroportos no total.")
    return aeroportos_data, grafo, iata_to_id

# --- Formatar Dados da Rota (Inclui Lat/Lon para ML) ---
def formatar_dados_rota(origem_id, destino_id, rank, rota_ids, distancia, aeroportos_data, tipo_rota="Padrão"):
    if not rota_ids or distancia == float('inf'):
        return None
    rota_iata_str = " -> ".join([aeroportos_data[id][3] for id in rota_ids])
    rota_id_str = " -> ".join([str(id) for id in rota_ids])
    tempo_total_h, horas, minutos, num_escalas = calcular_tempo_viagem(distancia, rota_ids)
    
    origem_data = aeroportos_data[origem_id]
    destino_data = aeroportos_data[destino_id]
    
    return {
        "Search_Origin_IATA": origem_data[3],
        "Origin_Lat": origem_data[0],
        "Origin_Lon": origem_data[1],
        "Search_Dest_IATA": destino_data[3],
        "Dest_Lat": destino_data[0],
        "Dest_Lon": destino_data[1],
        "Route_Rank": rank, 
        "Route_Type": tipo_rota, 
        "Is_Best_Route": rank == 1,
        "Total_Distance_km": round(distancia, 2), 
        "Total_Time_hr": round(tempo_total_h, 2),
        "Num_Stops": num_escalas, 
        "Num_Hops": len(rota_ids) - 1,
        "Route_IATA": rota_iata_str, 
        "Route_IDs": rota_id_str
    }

# --- Função de Treinamento de ML (sem alteração) ---
def train_route_model(log_file):
    print("\n--- 🤖 Treinador de Machine Learning ---")
    if not os.path.exists(log_file):
        print("Arquivo de log não encontrado. Pulando treinamento.")
        return None
    try:
        df = pd.read_csv(log_file)
        # Vamos treinar com TODAS as rotas, não apenas as melhores
        df_train = df.drop_duplicates(subset=['Route_IATA'])
        
        if len(df_train) < 10:
            print(f"Dados insuficientes ({len(df_train)} amostras). Pelo menos 10 são necessárias. Pulando treinamento.")
            return None
        print(f"Treinando modelo com {len(df_train)} amostras de rotas...")
        features = ['Origin_Lat', 'Origin_Lon', 'Dest_Lat', 'Dest_Lon', 'Num_Stops'] # Adiciona Num_Stops como feature
        target = 'Total_Distance_km'
        
        # Limpa dados onde Num_Stops pode ser NaN (embora não devesse)
        df_train = df_train.dropna(subset=features + [target])

        X = df_train[features]
        y = df_train[target]
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        model = RandomForestRegressor(n_estimators=100, random_state=42)
        model.fit(X_train, y_train)
        
        preds = model.predict(X_test)
        mae = mean_absolute_error(y_test, preds)
        score = model.score(X_test, y_test)
        
        print(f"Treinamento concluído!")
        print(f"  Score R² do Modelo: {score*100:.2f}%")
        print(f"  Erro Médio Absoluto: {mae:.2f} km")
        print("------------------------------------------")
        return model
    except Exception as e:
        print(f"Erro ao treinar modelo: {e}")
        return None

# --- Menu Interativo (sem alteração) ---
def get_airport_from_user(prompt, iata_to_id):
    while True:
        code = input(prompt).upper()
        if code in iata_to_id:
            return iata_to_id[code]
        else:
            print(f"Erro: Código IATA '{code}' não encontrado. Tente novamente.")

# --- SCRIPT PRINCIPAL (ML + 5 ROTAS PARA 1 VOO) ---
aeroportos_data, grafo, iata_to_id = load_data_and_graph()

if aeroportos_data is None:
    print("Saindo do script por falta de arquivos de dados.")
else:
    # 1. TREINAR O MODELO
    ml_model = train_route_model(ARQUIVO_LOG_ROTAS)
    
    # 2. OBTER A->B DO USUÁRIO
    origem_id = get_airport_from_user("\nDigite o código IATA de 3 letras da PARTIDA: ", iata_to_id)
    destino_id = get_airport_from_user("Digite o código IATA de 3 letras da CHEGADA: ", iata_to_id)
    all_airport_ids = aeroportos_data.keys()
    
    # 3. FAZER PREVISÃO COM ML
    if ml_model:
        o_lat, o_lon = aeroportos_data[origem_id][0], aeroportos_data[origem_id][1]
        d_lat, d_lon = aeroportos_data[destino_id][0], aeroportos_data[destino_id][1]
        # O modelo espera saber o N° de paradas. Vamos prever para 0, 1 e 2 paradas
        features_para_prever = [
            [o_lat, o_lon, d_lat, d_lon, 0], # Voo direto
            [o_lat, o_lon, d_lat, d_lon, 1], # 1 Parada
            [o_lat, o_lon, d_lat, d_lon, 2]  # 2 Paradas
        ]
        distancias_previstas = ml_model.predict(features_para_prever)
        print(f"\n--- 🤖 Previsão do ML ({aeroportos_data[origem_id][3]} -> {aeroportos_data[destino_id][3]}) ---")
        print(f"  > Dist. estimada (1 parada): {distancias_previstas[1]:.2f} km")
        print(f"  > Dist. estimada (2 paradas): {distancias_previstas[2]:.2f} km")

    # 4. GERAR TODAS AS ROTAS (REAIS + FAKES)
    candidatos_brutos = []
    
    # Rota 1 (A Melhor)
    print(f"\nCalculando Rota 1 (A Melhor)...")
    distancia_1, rota_1_ids = dijkstra(grafo, origem_id, destino_id, all_airport_ids)
    rota_1_data = formatar_dados_rota(origem_id, destino_id, 1, rota_1_ids, distancia_1, aeroportos_data, tipo_rota="Melhor Rota")
    
    if not rota_1_data:
        print("Não foi encontrado um caminho conectando os dois aeroportos.")
        exit()

    candidatos_brutos.append(rota_1_data)
    print(f"\n--- ✅ ROTA 1 (A MELHOR) ---")
    print(f"  Distância: {rota_1_data['Total_Distance_km']} km")
    print(f"  Paradas: {rota_1_data['Num_Stops']}")
    print(f"  Rota (IATA): {rota_1_data['Route_IATA']}\n")
    print(f"Buscando {NUMERO_DE_ROTAS_PARA_MOSTRAR - 1} 'aviões fakes' (rotas alternativas)...")

    # Gerar mais candidatos (Aviões Fakes)
    estrategias_de_sabotagem = []
    for i in range(len(rota_1_ids) - 1): # Banir cada voo da Rota 1
        edge = (rota_1_ids[i], rota_1_ids[i+1])
        estrategias_de_sabotagem.append({'edges': {edge}, 'nodes': set(), 'tipo': f"Evitando {aeroportos_data[edge[0]][3]}->{aeroportos_data[edge[1]][3]}"})
    hubs_proibidos = set(rota_1_ids[1:-1]) # Banir todos os hubs da Rota 1
    if hubs_proibidos:
        hubs_iata = ', '.join([aeroportos_data[id][3] for id in hubs_proibidos])
        estrategias_de_sabotagem.append({'edges': set(), 'nodes': hubs_proibidos, 'tipo': f"Evitando Hubs ({hubs_iata})"})

    # Roda o Dijkstra para cada estratégia
    for i, estrategia in enumerate(estrategias_de_sabotagem):
        print(f"Calculando Rota Alternativa {i+1} ({estrategia['tipo']})...")
        dist, rota_ids = dijkstra(grafo, origem_id, destino_id, all_airport_ids, 
                                  forbidden_nodes=estrategia['nodes'], 
                                  forbidden_edges=estrategia['edges'])
        if dist != float('inf'):
            data = formatar_dados_rota(origem_id, destino_id, i+2, rota_ids, dist, aeroportos_data, tipo_rota=estrategia['tipo'])
            if data: candidatos_brutos.append(data)

    # 5. FILTRAR, RANQUEAR E LOGAR
    rotas_unicas = list({r['Route_IATA']: r for r in candidatos_brutos if r}.values())
    rotas_unicas.sort(key=lambda x: x['Total_Distance_km'])
    
    dados_rotas_para_df = []
    for rank, rota_data in enumerate(rotas_unicas[:NUMERO_DE_ROTAS_PARA_MOSTRAR]):
        rota_data['Route_Rank'] = rank + 1
        rota_data['Is_Best_Route'] = (rank == 0)
        dados_rotas_para_df.append(rota_data)

    if dados_rotas_para_df:
        df = pd.DataFrame(dados_rotas_para_df)
        print(f"\n--- 📊 TOP {len(dados_rotas_para_df)} ROTAS ('Aviões Fakes') ENCONTRADAS ---")
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', 1000)
        print(df)
        try:
            # Anexa os dados ao log para treinar o ML
            header_log = not os.path.exists(ARQUIVO_LOG_ROTAS)
            df.to_csv(ARQUIVO_LOG_ROTAS, mode='a', header=header_log, index=False)
            print(f"\nDados das {len(df)} rotas salvos em '{ARQUIVO_LOG_ROTAS}' para treinar o ML.")
        except Exception as e:
            print(f"Erro ao salvar CSV de log: {e}")
    else:
        print("Nenhuma rota encontrada.")

    # 6. VISUALIZAÇÃO
    m = folium.Map(location=aeroportos_data[origem_id][:2], zoom_start=4, tiles="CartoDB darkmatter", no_wrap=True)
    for aero_id, data in aeroportos_data.items():
        folium.CircleMarker(
            location=(data[0], data[1]), radius=1, color='gray', fill=True,
            fill_color='gray', fill_opacity=0.3, popup=f"{data[3]} - {data[2]}"
        ).add_to(m)

    cores_rotas = ['cyan', 'yellow', 'orange', 'magenta', 'red']
    
    for i, rota_data in reversed(list(enumerate(dados_rotas_para_df))):
        rota_ids = [int(id_str) for id_str in rota_data['Route_IDs'].split(' -> ')]
        route_coords = [(aeroportos_data[id][0], aeroportos_data[id][1]) for id in rota_ids]
        
        cor = cores_rotas[i % len(cores_rotas)]
        peso = 5 if i == 0 else 3
        estilo = 'solid' if i == 0 else 'dashed'
        opacidade = 0.9 if i == 0 else 0.7
        
        folium.PolyLine(
            locations=route_coords, color=cor, weight=peso,
            dash_array='5, 5' if estilo == 'dashed' else None,
            opacity=opacidade,
            tooltip=f"Rank {rota_data['Route_Rank']} (Avião {i+1}): {rota_data['Route_IATA']} ({rota_data['Total_Distance_km']:.0f} km)"
        ).add_to(m)

    # Pinos para a Rota 1 (Sua Rota)
    if dados_rotas_para_df:
        rota_1_pinos_ids = [int(id_str) for id_str in dados_rotas_para_df[0]['Route_IDs'].split(' -> ')]
        for i, aero_id in enumerate(rota_1_pinos_ids):
            data = aeroportos_data[aero_id]
            coords = (data[0], data[1])
            popup_text = f"<b>{data[3]} ({data[2]})</b><br>{data[1]}"
            if i == 0:
                try: icon = folium.CustomIcon('meu_aviao.png', icon_size=(40, 40))
                except Exception: icon = folium.Icon(color='green', icon='plane-departure', prefix='fa')
                popup_text = f"<b>PARTIDA (Sua Rota):</b><br>{popup_text}"
            elif i == len(rota_1_pinos_ids) - 1:
                icon = folium.Icon(color='red', icon='plane-arrival', prefix='fa')
                popup_text = f"<b>CHEGADA:</b><br>{popup_text}"
            else:
                icon = folium.Icon(color='orange', icon='map-pin', prefix='fa')
                popup_text = f"<b>Escala {i}:</b><br>{popup_text}"
            folium.Marker(location=coords, popup=popup_text, icon=icon).add_to(m)

    map_file = "simulacao_rotas_fakes.html"
    m.save(map_file)
    print(f"\nMapa gerado e salvo como '{map_file}'. Abra no seu navegador para visualizar.")