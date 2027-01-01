import threading

import gradio as gr
import httpx
import spaces
import uvicorn
from fastapi import Request, Response
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware

from main import app as fastapi_app


def start_api():
    uvicorn.run(fastapi_app, host="127.0.0.1", port=8000)


threading.Thread(target=start_api, daemon=True).start()


@spaces.GPU
def gpu_ping():
    return "Ready"


class APIProxyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        is_zain_path = path == "/zain" or path.startswith("/zain/")
        is_fastapi_path = (
            path == "/admin"
            or path.startswith("/admin/")
            or path == "/api"
            or path.startswith("/api/")
            or path == "/static"
            or path.startswith("/static/")
        )
        if not is_zain_path and not is_fastapi_path:
            return await call_next(request)

        if is_zain_path:
            upstream_path = path[len("/zain") :] or "/"
        else:
            upstream_path = path
        url = f"http://127.0.0.1:8000{upstream_path}"
        if request.url.query:
            url += f"?{request.url.query}"

        async with httpx.AsyncClient() as client:
            resp = await client.request(
                request.method,
                url,
                headers={
                    key: value
                    for key, value in request.headers.items()
                    if key.lower() not in {"host", "content-length", "transfer-encoding"}
                },
                content=await request.body(),
                follow_redirects=False,
            )

        excluded = {"content-encoding", "transfer-encoding", "content-length"}
        headers = {
            key: value
            for key, value in resp.headers.items()
            if key.lower() not in excluded
        }
        return Response(content=resp.content, status_code=resp.status_code, headers=headers)


with gr.Blocks(css="body, .gradio-container {margin:0 !important; padding:0 !important; max-width:100% !important;} footer {display:none !important;}") as demo:
    gr.HTML('<iframe src="/zain/" style="position:fixed; top:0; left:0; width:100vw; height:100vh; border:none; z-index:9999;"></iframe>')
    gr.Button("Zain", visible=False).click(gpu_ping)

demo.launch(
    server_name="0.0.0.0",
    server_port=7860,
    app_kwargs={
        "middleware": [
            Middleware(APIProxyMiddleware),
        ]
    },
)
