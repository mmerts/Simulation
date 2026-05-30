"""İnteraktif 'god mode' web sunucusu (FastAPI + WebSocket).

Simülasyon arka planda gerçek-zaman koşar; her tick'te durum tüm bağlı
tarayıcılara yayınlanır. Tarayıcıdan gelen tanrı komutları adımlar arasında
uygulanır (tek iş parçacıklı asyncio → kilide gerek yok).

Çalıştır:  python -m sim.serve      → http://localhost:8000
"""

from __future__ import annotations

import asyncio
import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from sim.config import SimConfig
from sim.model import World

WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web")


class Session:
    """Tek paylaşılan dünya + oynatma durumu."""

    def __init__(self, config: SimConfig) -> None:
        self.base_config = config
        self.model = World(config)
        self.paused = True       # kullanıcı 'oynat' diyene kadar duraklı başlar
        self.sps = 4.0           # saniyedeki adım (hız)
        self.clients: set[WebSocket] = set()

    def reset(self) -> None:
        self.model = World(self.base_config)
        self.paused = True

    def apply(self, cmd: dict) -> dict | None:
        """Bir tanrı komutu uygular. İsteğe bağlı, o istemciye özel yanıt döndürür."""
        c = cmd.get("cmd")
        m = self.model
        if c == "play":
            self.paused = False
        elif c == "pause":
            self.paused = True
        elif c == "step":
            m.step()
        elif c == "reset":
            self.reset()
        elif c == "speed":
            self.sps = max(0.5, min(30.0, float(cmd.get("value", 4))))
        elif c == "drop_food":
            m.god_drop_food(int(cmd["x"]), int(cmd["y"]), radius=int(cmd.get("r", 2)))
        elif c == "famine":
            m.god_famine(int(cmd["x"]), int(cmd["y"]), radius=int(cmd.get("r", 4)))
        elif c == "spawn":
            m.god_spawn(int(cmd["x"]), int(cmd["y"]), sex=cmd.get("sex"))
        elif c == "smite":
            m.god_smite(int(cmd["id"]))
        elif c == "inspect":
            return {"type": "inspect", "data": m.inspect(int(cmd["id"]))}
        return None

    def state_message(self) -> dict:
        st = self.model.state_dict()
        st["type"] = "state"
        st["paused"] = self.paused
        st["sps"] = self.sps
        st["running"] = self.model.running
        return st


def create_app(config: SimConfig | None = None) -> FastAPI:
    app = FastAPI(title="Agent World — God Mode")
    session = Session(config or SimConfig())
    app.state.session = session

    if os.path.isdir(WEB_DIR):
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.get("/")
    async def index():
        return FileResponse(os.path.join(WEB_DIR, "index.html"))

    async def broadcast(message: dict) -> None:
        dead = []
        for ws in list(session.clients):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            session.clients.discard(ws)

    async def sim_loop():
        while True:
            if not session.paused and session.model.running:
                session.model.step()
                await broadcast(session.state_message())
                await asyncio.sleep(1.0 / session.sps)
            else:
                await asyncio.sleep(0.1)

    @app.on_event("startup")
    async def _start():
        app.state.loop_task = asyncio.create_task(sim_loop())

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await ws.accept()
        session.clients.add(ws)
        await ws.send_json(session.state_message())  # ilk kare
        try:
            while True:
                cmd = await ws.receive_json()
                reply = session.apply(cmd)
                if reply is not None:
                    await ws.send_json(reply)
                # komut sonrası anlık durum güncellemesi (duraklıyken de görünür)
                await ws.send_json(session.state_message())
        except WebSocketDisconnect:
            pass
        finally:
            session.clients.discard(ws)

    return app


app = create_app()


def main() -> None:
    import uvicorn
    port = int(os.environ.get("PORT", "8000"))
    print(f"God-mode sunucusu: http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")


if __name__ == "__main__":
    main()
