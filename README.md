# LangChain & LangGraph Masterclass

Demo notebooks for the 60-minute masterclass on building reliable AI agents.

## Featured: Interactive Incident Response Demo

The star of the show is the **Interactive CLI Demo** - a beautiful terminal UI for the 7-agent incident response system:

```bash
# Install dependencies
pip install rich questionary langgraph langchain langchain-openai python-dotenv

# Run the interactive demo
python demo5_cli.py
```

**Features demonstrated:**
- **Parallel Execution** - Analysis agents run simultaneously
- **Human-in-the-Loop** - Arrow-key menus at decision checkpoints
- **Conditional Routing** - Security incidents skip auto-remediation
- **Dynamic Scenarios** - Generate random incidents with an LLM
- **On-call Simulation** - Respond as the on-call engineer

## Setup

### 1. Set Your API Key

Create a `.env` file in this directory:

```bash
echo "OPENAI_API_KEY=your-api-key-here" > .env
```

### 2. Run the Interactive Demo (Recommended)

```bash
pip install rich questionary langgraph langchain langchain-openai python-dotenv
python demo5_cli.py
```

### 3. Or Run Jupyter Notebooks

Each notebook has a `%pip install` cell at the top that installs all required packages automatically. Just:

1. Open a notebook in VS Code
2. Select any Python kernel (top-right)
3. Run the first cell to install dependencies
4. Run the rest!

## Demo Files

### Jupyter Notebooks

| Notebook | Description | Time |
|----------|-------------|------|
| `demo1_simple_chain.ipynb` | Basic LCEL chain (prompt → model → parser) | 3 min |
| `demo2_react_agent.ipynb` | ReAct agent with search + calculator tools | 3 min |
| `demo3_langgraph_single.ipynb` | LangGraph with explicit state and persistence | 3 min |
| `demo4_multi_agent.ipynb` | Multi-agent supervisor pattern | 4 min |

### CLI Demo

| File | Description |
|------|-------------|
| `demo5_cli.py` | **Interactive Incident Response** - Beautiful terminal UI with parallel agents, human-in-the-loop, and streaming |
| `demo5_scenarios.py` | Scenario generator + predefined incidents |

## Project Structure

```
langchain_presentation/
├── README.md                       # This file
├── .env                            # API keys (create this)
├── slides.md                       # Marp presentation source
├── slides.pdf                      # Exported PDF
├── slides.pptx                     # Exported PowerPoint
├── image-prompts.md                # AI image generation prompts
│
├── demo1_simple_chain.ipynb        # Demo 1: LCEL Basics
├── demo2_react_agent.ipynb         # Demo 2: ReAct Agent
├── demo3_langgraph_single.ipynb    # Demo 3: LangGraph State
├── demo4_multi_agent.ipynb         # Demo 4: Multi-Agent
│
├── demo5_cli.py                    # ⭐ Interactive CLI demo
├── demo5_scenarios.py              # Scenario generator
│
├── images/                         # Generated slide images
└── docs/
    └── incident_response_architecture.md
```

## LangGraph Features in Demo 5

| Feature | How It's Demonstrated |
|---------|----------------------|
| **Parallel Execution** | Business, Technical, and Comms agents run simultaneously |
| **Conditional Edges** | Security incidents skip remediation entirely |
| **Human-in-the-Loop** | `interrupt_before` pauses for user decisions |
| **State Persistence** | `MemorySaver` enables resume from checkpoints |
| **Cycles** | Low confidence can loop back to re-analyze |

## Troubleshooting

### CLI: "No module named X"
```bash
pip install rich questionary langgraph langchain langchain-openai python-dotenv
```

### Notebooks: "No module named X"
Run the `%pip install` cell at the top of the notebook first.

### API key not found
Make sure `.env` file exists with `OPENAI_API_KEY=sk-...`

### Arrow keys not working in CLI
If `questionary` isn't installed, the CLI falls back to numbered input. Install it:
```bash
pip install questionary
```
