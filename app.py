import gradio as gr
import spaces
import uvicorn

from main import app


with gr.Blocks() as demo:
    output = gr.Textbox(label="GPU status")

    @spaces.GPU
    def run_gpu():
        return "ok"

    gr.Button("Run GPU check").click(fn=run_gpu, outputs=output)


app = gr.mount_gradio_app(app, demo, path="/gradio")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)
