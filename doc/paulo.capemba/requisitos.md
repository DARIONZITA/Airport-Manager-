# Requisitos e instalação

## O que é preciso

| Ferramenta | Versão | Para quê | Estado no PC de paulo.capemba | Como instalar |
|---|---|---|---|---|
| Python | 3.15.3 | Correr toda a parte de IA | Já existia | `winget install Python.Python.3.15` |
| Git | qualquer | Partilhar o código | Já existia | `winget install Git.Git` |
| numpy | 2.6.0 | Cálculo e números aleatórios | Instalado no `.venv` | ver abaixo |
| pandas | 3.1.2 | Ler e gravar o CSV | Instalado no `.venv` | ver abaixo |
| scikit-learn | 1.10.0 | Modelos de ML | Instalado no `.venv` | ver abaixo |
| joblib | 1.6.0 | Guardar os modelos | Instalado no `.venv` | ver abaixo |
| matplotlib | 3.11.2 | Gráficos | Instalado no `.venv` | ver abaixo |
| Godot | 4.8 | Ver a IA dentro do jogo (P3.3 a P3.5) | Instalado com o winget | `winget install GodotEngine.GodotEngine` |
| FastAPI, uvicorn, httpx, NetworkX, OR-Tools | ver `requirements-p2.txt` | Servidor, pesquisa e CSP | Instalado no `.venv` | ver abaixo |

## Instalar as bibliotecas

Em PowerShell, na raiz do projecto:

```powershell
python -m venv backend_ai/.venv
backend_ai/.venv/Scripts/python -m pip install -r backend_ai/requirements-ml.txt -r backend_ai/requirements-p2.txt
```

O download pode demorar vários minutos. As bibliotecas ficam só em `backend_ai/.venv`, que não vai para o Git: cada membro cria o seu.

## É preciso o Godot?

- **P3.1 e P3.2:** não. É só Python.
- **P3.3 a P3.5:** os endpoints fazem-se e testam-se sem Godot, mas é preciso para os ligar ao jogo e ver o resultado.
- **P3.6 e P3.7:** não. Correm sem abrir o jogo.

## Abrir o jogo

O winget pode não criar o comando `godot`. Nesse caso, em PowerShell e na raiz do projecto:

```powershell
$godot = (Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\GodotEngine*\Godot*_win64.exe").FullName
& $godot --path .       # jogar
& $godot --path . -e    # abrir no editor
```

Na primeira vez, abrir no editor, para os modelos 3D serem importados.

## Atenção às versões

- Um `.joblib` só é fiável com a versão do scikit-learn que o criou. Se ela mudar, treinar de novo.
- No Python 3.15, em 30/12/2026, o `pip` só encontrou o OR-Tools (Pessoa 2) em pré-lançamento (`10.0.0rc1`). Convém a equipa decidir em conjunto a versão do Python.
