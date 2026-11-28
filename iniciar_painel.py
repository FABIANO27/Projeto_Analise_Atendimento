"""
Inicia o painel do Instituto Ubuntu e gera o link de acesso no navegador.

Uso:  python iniciar_painel.py

Links gerados:
  - Local:        http://localhost:8501          (abre automaticamente no navegador)
  - Rede local:   http://<IP-da-máquina>:8501    (outros computadores na mesma rede)
  - Público:      opcional, via ngrok. Defina a variável NGROK_AUTHTOKEN e instale: pip install pyngrok
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

PORTA = int(os.environ.get("PORTA", 8501))
APP = Path(__file__).with_name("app.py")


def ip_local() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def aguardar(url: str, tentativas: int = 60) -> bool:
    for _ in range(tentativas):
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.5)
    return False


def link_publico():
    token = os.environ.get("NGROK_AUTHTOKEN")
    if not token:
        return None
    try:
        from pyngrok import ngrok
    except ImportError:
        print("Para o link público, instale: pip install pyngrok")
        return None
    ngrok.set_auth_token(token)
    return ngrok.connect(addr=PORTA, proto="http").public_url


def main():
    servidor = subprocess.Popen([
        sys.executable, "-m", "streamlit", "run", str(APP),
        "--server.port", str(PORTA),
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
    ])
    local = f"http://localhost:{PORTA}"
    if not aguardar(local):
        print("O painel não iniciou. Verifique se o Streamlit e as dependências estão instalados.")
        servidor.terminate()
        return

    print("\n" + "=" * 60)
    print(" PAINEL INSTITUTO UBUNTU · LINKS DE ACESSO")
    print(f" Local:        {local}")
    print(f" Rede local:   http://{ip_local()}:{PORTA}")
    publico = link_publico()
    if publico:
        print(f" Público:      {publico}")
    print("=" * 60)
    print(" Pressione Ctrl+C para encerrar.\n")

    webbrowser.open(local)
    try:
        servidor.wait()
    except KeyboardInterrupt:
        servidor.terminate()
        print("Painel encerrado.")


if __name__ == "__main__":
    main()
