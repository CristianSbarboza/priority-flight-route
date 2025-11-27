# ✈️ FlightOps - Sistema de Otimização de Rotas Aéreas

![Status](https://img.shields.io/badge/Status-Concluído-success)
![Python](https://img.shields.io/badge/Python-3.x-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## 📋 Sobre o Projeto
O **FlightOps** é um software de suporte à decisão para logística aérea que utiliza o **Algoritmo de Dijkstra** e **Teoria dos Grafos** para calcular rotas otimizadas em tempo real. O sistema simula condições climáticas adversas ("Chaos Mode") para demonstrar a capacidade de recálculo dinâmico de rotas.

Desenvolvido como requisito parcial para a disciplina de [Nome da Disciplina], focado em Estrutura de Dados e Algoritmos.

---

## 🚀 Funcionalidades Principais
- **Cálculo de Rota Mínima:** Utiliza Dijkstra para encontrar o caminho de menor custo.
- **Visualização 3D:** Globo interativo (Deck.gl) para visualização de rotas geodésicas.
- **Chaos Mode:** Simulação de tempestades/tráfego randomizando pesos das arestas.
- **Dashboard:** Métricas de distância, tempo e economia em tempo real.
- **Machine Learning:** Módulo básico de aprendizado com histórico de voos.

---

## 🛠️ Tecnologias Utilizadas
- **Backend:** Python 3.12
- **Frontend:** HTML5, CSS3, JavaScript (Eel Framework)
- **Visualização:** Deck.gl (WebGL), Chart.js
- **Dados:** Pandas, Scikit-learn

---

## 📦 Como Rodar o Projeto

### Pré-requisitos
- Python 3.10 ou superior instalado.
- Navegador Google Chrome ou Edge.

### Passo a Passo
1. **Clone o repositório** (ou extraia o arquivo zip):
   ```bash
   git clone https://github.com/seu-usuario/flightops.git
   cd flightops
   ```

2. **Crie um ambiente virtual (Opcional, mas recomendado):**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Linux/Mac:
   source venv/bin/activate
   ```

3. **Instale as dependências:**
   ```bash
   pip install eel pandas scikit-learn
   ```

4. **Execute a aplicação:**
   ```bash
   python main.py
   ```

5. **Acesse:**
   O sistema abrirá automaticamente uma janela do navegador com a interface do FlightOps.

---

## 📂 Estrutura de Arquivos
```
FlightOps/
├── Database/          # Arquivos .dat (aeroportos/rotas) e logs
├── docs/              # Documentação, Slides e Diagramas
├── web/               # Interface (HTML, CSS, JS)
├── main.py            # Código Fonte Principal (Backend)
└── README.md          # Este arquivo
```

---

## 👨‍💻 Autores
- **Felipe**
- **Cristian**
- **Andrey**
- **Endriel**
