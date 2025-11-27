import eel
import math
import heapq
import pandas as pd
import os
import random
import json
import string
import datetime
from collections import defaultdict, Counter
from sklearn.ensemble import RandomForestRegressor

# --- CONSTANTES ---
eel.init('web')
VELOCIDADE_CRUZEIRO_KMH = 850
TEMPO_ESCALA_H = 3
MAX_PINOS_MAPA = 500
LOG_FILE = 'Database/route_log.csv'

# --- ESTADO GLOBAL ---
LAST_CALCULATED_ROUTES = []
LAST_OID = None

class UserManager:
    def __init__(self):
        self.users = {}
        self.load_env_users()

    def load_env_users(self):
        try:
            if os.path.exists('.env'):
                with open('.env', 'r') as f:
                    for line in f:
                        if line.startswith("USERS="):
                            json_str = line.replace("USERS=", "").strip()
                            self.users = json.loads(json_str)
                            break
            print(f"=== USUÁRIOS CARREGADOS: {list(self.users.keys())} ===")
        except Exception as e:
            print(f"Erro ao carregar .env: {e}")
            self.users = {"admin": "admin"}

    def verify(self, u, p):
        print(f"Login attempt: {u}")
        return self.users.get(u) == p

class IntelUnit:
    def __init__(self): self.model=None; self.is_trained=False; self._train_model()
    def _train_model(self):
        if not os.path.exists(LOG_FILE): os.makedirs('Database', exist_ok=True); open(LOG_FILE,'w').write("Date,Origin,Dest,Total_Dist,Savings_km\\n"); return
        try: pd.read_csv(LOG_FILE); self.is_trained=True 
        except: pass
    def predict_distance(self, o, d): 
        return "Calculando..." 
    def save_learning(self, o, d, dist, sav):
        try: pd.DataFrame([{'Date':datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),'Origin':o,'Dest':d,'Total_Dist':dist,'Savings_km':sav}]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE) or os.stat(LOG_FILE).st_size==0, index=False)
        except: pass

class AeroNet:
    def __init__(self): self.airports={}; self.iata_map={}; self.base_graph=defaultdict(dict); self.active_graph=defaultdict(dict); self.airport_connectivity=Counter(); self._load_real_data()
    def _haversine(self, lat1, lon1, lat2, lon2):
        R=6371.0; lat1,lon1,lat2,lon2 = map(math.radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
        a = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
        return R*2*math.atan2(math.sqrt(a), math.sqrt(1-a))
    def _load_real_data(self):
        print("--- Carregando Dados ---")
        try:
            df = pd.read_csv('Database/airports.dat', header=None, encoding='utf-8', low_memory=False).replace({'\\N':pd.NA}).dropna(subset=[0,4,6,7])
            for _,r in df.iterrows(): 
                if len(str(r[4]))==3: self.airports[int(r[0])]=(float(r[6]), float(r[7]), str(r[1]), str(r[4]).upper()); self.iata_map[str(r[4]).upper()]=int(r[0])
            df_r = pd.read_csv('Database/routes.dat', header=None, encoding='utf-8', low_memory=False).replace({'\\N':pd.NA}).dropna(subset=[3,5])
            for _,r in df_r.iterrows():
                try:
                    s,d=int(r[3]),int(r[5])
                    if s in self.airports and d in self.airports:
                        dst = self._haversine(*self.airports[s][:2], *self.airports[d][:2])
                        if dst>0: self.base_graph[s][d]=dst; self.airport_connectivity[s]+=1; self.airport_connectivity[d]+=1
                except: continue
        except Exception as e: print(f"Erro Data: {e}")
        self.reset_weights()
    def reset_weights(self): self.active_graph=defaultdict(dict); [self.active_graph[u].update(n) for u,n in self.base_graph.items()]
    def randomize_weather(self): self.active_graph=defaultdict(dict); [self.active_graph[u].update({v:w*random.uniform(0.9,2.5) for v,w in n.items()}) for u,n in self.base_graph.items()]

class FlightComputer:
    def __init__(self, net): self.net=net
    def run_dijkstra(self, s, e, f=None):
        f=f or set(); dists={n:float('inf') for n in self.net.airports}; dists[s]=0; prev={n:None for n in self.net.airports}; pq=[(0,s)]
        while pq:
            d,u=heapq.heappop(pq)
            if d>dists[u]: continue
            if u==e: break
            if u in self.net.active_graph:
                for v,w in self.net.active_graph[u].items():
                    if (u,v) in f: continue
                    nd=d+w
                    if nd<dists[v]: dists[v]=nd; prev[v]=u; heapq.heappush(pq,(nd,v))
        p=[]; c=e
        if dists[e]==float('inf'): return float('inf'),[]
        while c is not None: p.append(c); c=prev[c]
        return dists[e], p[::-1]
    def format_route(self, ids, dist, rank, type_str):
        t = (dist/VELOCIDADE_CRUZEIRO_KMH)+((len(ids)-2 if len(ids)>2 else 0)*TEMPO_ESCALA_H)
        route_id = f"route_{rank}_{random.randint(1000,9999)}"
        return {
            "id": route_id,
            "Route_Rank":rank, 
            "Route_Type":type_str,
            "Total_Distance_km":int(dist), 
            "Total_Time_fmt":f"{int(t)}h {int((t%1)*60)}m", 
            "Route_IATA":" ➝ ".join([self.net.airports[i][3] for i in ids]), 
            "Route_IDs":"->".join(map(str,ids))
        }

# --- INSTANCIAS ---
user_manager = UserManager()
system_net = AeroNet()
flight_cpu = FlightComputer(system_net)
intel_unit = IntelUnit()

# --- MAP GENERATOR (DECK.GL GLOBE) ---
def create_map(center, routes=None, highlight_id=None):
    # Globe View State
    view_state = {
        "latitude": center[0],
        "longitude": center[1],
        "zoom": 1.5,
        "minZoom": 0,
        "maxZoom": 20
    }

    deck_routes = []
    deck_airports = []
    
    # Colors (RGB)
    C_MAIN = [0, 229, 255]
    C_WHITE = [255, 255, 255]
    C_DIM = [80, 80, 80]
    PALETTE = [[255, 0, 255], [255, 255, 0], [255, 165, 0]]

    if routes:
        routes_sorted = sorted(routes, key=lambda x: 1 if (highlight_id and x['id'] == highlight_id) else 0)
        for r in routes_sorted:
            try:
                path_ids = r['Route_IDs'].split('->')
                coords = [system_net.airports[int(i)][:2] for i in path_ids]
                
                for i in range(len(coords)-1):
                    start = [coords[i][1], coords[i][0]] # Lon, Lat
                    end = [coords[i+1][1], coords[i+1][0]]
                    
                    rank = r['Route_Rank']
                    is_highlighted = (highlight_id and r['id'] == highlight_id)
                    
                    if highlight_id:
                        color = C_WHITE if is_highlighted else C_DIM
                        width = 5 if is_highlighted else 1
                    else:
                        color = C_MAIN if rank == 1 else PALETTE[rank % len(PALETTE)]
                        width = 3 if rank == 1 else 2
                    
                    deck_routes.append({
                        "from": start, "to": end, "color": color, "width": width,
                        "tooltip": f"{r['Route_Type']} ({r['Total_Distance_km']}km)"
                    })
                    
                # Start/End Markers
                deck_airports.append({"coords": [coords[0][1], coords[0][0]], "color": [0, 255, 0], "radius": 30000, "name": "Origin", "code": "ORG"})
                deck_airports.append({"coords": [coords[-1][1], coords[-1][0]], "color": [255, 0, 0], "radius": 30000, "name": "Dest", "code": "DST"})
                
            except: continue

    # Add Hubs
    hubs = [id for id, _ in system_net.airport_connectivity.most_common(MAX_PINOS_MAPA)]
    for id in hubs:
        if id in system_net.airports:
            l, n, _, i = system_net.airports[id]
            deck_airports.append({
                "coords": [n, l], # Lon, Lat
                "color": [0, 229, 255, 150],
                "name": n,
                "code": i,
                "radius": 15000
            })

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset='UTF-8'>
        <script src="https://unpkg.com/deck.gl@8.9.30/dist.min.js"></script>
        <style>
            body {{ margin: 0; padding: 0; overflow: hidden; background: #000; font-family: sans-serif; }}
            #tooltip {{
                position: absolute; z-index: 1; pointer-events: none; display: none;
                background: rgba(0, 0, 0, 0.9); color: #00f3ff; border: 1px solid #333;
                padding: 8px; border-radius: 4px; font-size: 10px; text-transform: uppercase;
            }}
            #popup {{
                position: absolute; z-index: 2; display: none;
                background: rgba(10, 10, 15, 0.95); border: 1px solid #00e5ff;
                padding: 10px; border-radius: 8px; width: 140px; text-align: center;
                box-shadow: 0 0 20px rgba(0, 229, 255, 0.3);
            }}
            #popup b {{ color: white; display: block; margin-bottom: 5px; font-size: 14px; }}
            #popup button {{
                width: 100%; margin: 4px 0; padding: 6px; border: none; cursor: pointer;
                font-weight: bold; border-radius: 4px; transition: 0.2s;
            }}
            .btn-org {{ background: #444; color: white; }}
            .btn-org:hover {{ background: #666; }}
            .btn-dst {{ background: #00e5ff; color: black; }}
            .btn-dst:hover {{ background: #fff; }}
        </style>
    </head>
    <body>
        <div id="container" style="width: 100vw; height: 100vh;"></div>
        <div id="tooltip"></div>
        <div id="popup">
            <b id="popup-title">CODE</b>
            <div id="popup-name" style="color:#aaa; font-size:10px; margin-bottom:8px">Name</div>
            <button class="btn-org" onclick="setOrigin()">FROM HERE</button>
            <button class="btn-dst" onclick="setDest()">TO HERE</button>
        </div>
        <script>
            // Ensure deck is loaded
            if (typeof deck === 'undefined') {{
                alert("Erro ao carregar mapa 3D. Verifique a internet.");
            }}

            const {{DeckGL, ArcLayer, ScatterplotLayer, TileLayer, BitmapLayer}} = deck;
            const GlobeView = deck.GlobeView || deck._GlobeView;

            const routesData = {json.dumps(deck_routes)};
            const airportsData = {json.dumps(deck_airports)};
            const initialViewState = {json.dumps(view_state)};
            let selectedAirportCode = null;

            // Earth Texture
            const earthLayer = new TileLayer({{
                data: 'https://c.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}.png',
                minZoom: 0,
                maxZoom: 19,
                tileSize: 256,
                renderSubLayers: props => {{
                    const {{bbox: {{west, south, east, north}}}} = props.tile;
                    return new BitmapLayer(props, {{
                        data: null,
                        image: props.data,
                        bounds: [west, south, east, north]
                    }});
                }}
            }});

            const deckgl = new DeckGL({{
                container: 'container',
                views: new GlobeView(),
                initialViewState: initialViewState,
                controller: true,
                parameters: {{
                    cull: true,
                    depthTest: true
                }},
                layers: [
                    earthLayer,
                    new ArcLayer({{
                        id: 'arcs',
                        data: routesData,
                        getSourcePosition: d => d.from,
                        getTargetPosition: d => d.to,
                        getSourceColor: d => d.color,
                        getTargetColor: d => d.color,
                        getWidth: d => d.width,
                        pickable: true,
                        onHover: info => updateTooltip(info)
                    }}),
                    new ScatterplotLayer({{
                        id: 'airports',
                        data: airportsData,
                        getPosition: d => d.coords,
                        getRadius: d => d.radius,
                        getFillColor: d => d.color,
                        pickable: true,
                        autoHighlight: true,
                        highlightColor: [255, 255, 255, 255],
                        onHover: info => updateTooltip(info),
                        onClick: info => showPopup(info)
                    }})
                ]
            }});

            function updateTooltip(info) {{
                const el = document.getElementById('tooltip');
                const popup = document.getElementById('popup');
                
                // Only show tooltip if popup is NOT visible
                if (info.object && popup.style.display !== 'block') {{
                    el.innerHTML = info.object.tooltip || info.object.name;
                    el.style.display = 'block';
                    el.style.left = info.x + 'px';
                    el.style.top = info.y + 'px';
                }} else {{
                    el.style.display = 'none';
                }}
            }}

            function showPopup(info) {{
                const el = document.getElementById('popup');
                if (info.object && info.object.code) {{
                    selectedAirportCode = info.object.code;
                    document.getElementById('popup-title').innerText = info.object.code;
                    document.getElementById('popup-name').innerText = info.object.name;
                    el.style.display = 'block';
                    el.style.left = info.x + 'px';
                    el.style.top = info.y + 'px';
                    // Hide tooltip when popup opens
                    document.getElementById('tooltip').style.display = 'none';
                }} else {{
                    el.style.display = 'none';
                }}
            }}

            // Close popup on map click (background)
            deckgl.setProps({{
                onClick: (info) => {{
                    if (!info.object) document.getElementById('popup').style.display = 'none';
                }}
            }});

            function setOrigin() {{
                if(selectedAirportCode) parent.selectAirport(selectedAirportCode, 'origin');
                document.getElementById('popup').style.display = 'none';
            }}
            function setDest() {{
                if(selectedAirportCode) parent.selectAirport(selectedAirportCode, 'dest');
                document.getElementById('popup').style.display = 'none';
            }}
        </script>
    </body>
    </html>
    """

    if not os.path.exists('web'): os.makedirs('web')
    
    import glob
    for f in glob.glob("web/map_*.html"):
        try: os.remove(f)
        except: pass
        
    filename = f"map_{random.randint(100000, 999999)}.html"
    with open(f'web/{filename}', 'w', encoding='utf-8') as f:
        f.write(html_content)
        
    return filename

# --- API EXPOSTA ---
@eel.expose
def check_login(u, p):
    print(f"Checking login for {u}")
    return user_manager.verify(u, p)

@eel.expose
def init_map(): return create_map([-23.43, -46.47])

@eel.expose
def update_layers(show_main, show_aux, highlight_id=None):
    global LAST_CALCULATED_ROUTES, LAST_OID
    if not LAST_CALCULATED_ROUTES: return create_map([-23.43, -46.47])
    
    filtered = []
    for r in LAST_CALCULATED_ROUTES:
        if r['Route_Rank'] == 1 and show_main: filtered.append(r)
        elif r['Route_Rank'] > 1 and show_aux: filtered.append(r)
    
    center = system_net.airports[LAST_OID][:2] if LAST_OID else [-23.43, -46.47]
    return create_map(center, filtered, highlight_id)

@eel.expose
def get_dashboard_data():
    s = {"total_trips":0,"total_km":0,"saved_km":0,"saved_time_h":0,"recent_trips":[]}
    if os.path.exists(LOG_FILE):
        try:
            df=pd.read_csv(LOG_FILE)
            if 'Savings_km' in df.columns: s["saved_km"]=int(df['Savings_km'].sum()); s["saved_time_h"]=int(s["saved_km"]/VELOCIDADE_CRUZEIRO_KMH)
            s["total_trips"]=len(df); s["total_km"]=int(df['Total_Dist'].sum()); s["recent_trips"]=df.tail(15).iloc[::-1].to_dict('records')
        except: pass
    return s

@eel.expose
def request_route(o, d, chaos):
    try:
        global LAST_CALCULATED_ROUTES, LAST_OID
        o, d = o.upper().strip(), d.upper().strip()
        if o not in system_net.iata_map or d not in system_net.iata_map: 
            return {"status":"error", "msg":"Aeroporto inválido"}
        
        oid, did = system_net.iata_map[o], system_net.iata_map[d]
        
        eel.update_progress(10)
        eel.sleep(0.01)
        
        if chaos: system_net.randomize_weather()
        else: system_net.reset_weights()
        
        routes = []
        eel.update_progress(30)
        
        d1, p1 = flight_cpu.run_dijkstra(oid, did)
        
        savings = 0
        if p1:
            routes.append(flight_cpu.format_route(p1, d1, 1, "Rota Principal"))
            if chaos:
                alts=[]
                att=0
                total_attempts = 4
                for i in range(len(p1)-1):
                    if att>=total_attempts: break
                    
                    # Progress update
                    prog = 30 + int((att / total_attempts) * 50)
                    eel.update_progress(prog)
                    eel.sleep(0.01)
                    
                    # Original logic: avoid specific edge
                    da, pa = flight_cpu.run_dijkstra(oid, did, {(p1[i], p1[i+1])})
                    if pa:
                        r = flight_cpu.format_route(pa, da, att+2, f"Opção {att+1}")
                        if r['Route_IATA'] not in [x['Route_IATA'] for x in routes]:
                            routes.append(r); alts.append(da); att+=1
                if alts: savings = int(max(0, (sum(alts)/len(alts)) - d1))

        if not routes: return {"status":"error", "msg":"Sem rota"}
        
        eel.update_progress(90)
        intel_unit.save_learning(o, d, d1, savings)
        LAST_CALCULATED_ROUTES = routes; LAST_OID = oid
        
        map_url = create_map(system_net.airports[oid][:2], routes)
        eel.update_progress(100)
        
        return {"status":"success", "routes":routes, "map_url":map_url, "ai_prediction": "Calculado"}

    except Exception as e:
        print(f"Erro no backend: {e}")
        return {"status":"error", "msg": f"Erro interno: {str(e)}"}

if __name__ == "__main__":
    eel.start('index.html', size=(1200, 800))