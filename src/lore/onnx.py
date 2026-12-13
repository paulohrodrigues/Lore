"""ONNX CPU inference shared with the offline evaluation."""

from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Any

from lore.artifacts import VARIANTS

THREADS = 4


def onnx_encoder(root: Path, variant: str, np: Any) -> Callable[[list[str]], Any]:
    name, weights = VARIANTS[variant]
    directory = root / name
    ort = import_module("onnxruntime")
    options = ort.SessionOptions()
    options.intra_op_num_threads = THREADS
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(directory / weights),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    tokenizer_file = "onnx/tokenizer.json" if name == "bge-full" else "tokenizer.json"
    tokenizer = import_module("tokenizers").Tokenizer.from_file(
        str(directory / tokenizer_file)
    )
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
    tokenizer.enable_truncation(max_length=128 if name == "mini" else 512)
    names = {item.name for item in session.get_inputs()}
    output_names = [item.name for item in session.get_outputs()]
    output = (
        "sentence_embedding"
        if "sentence_embedding" in output_names
        else "last_hidden_state"
    )

    def embed(texts: list[str]) -> Any:
        encoded = tokenizer.encode_batch(texts)
        ids = np.asarray([item.ids for item in encoded], dtype=np.int64)
        mask = np.asarray([item.attention_mask for item in encoded], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in names:
            feed["token_type_ids"] = np.zeros_like(ids)
        hidden = session.run([output], feed)[0]
        if output == "sentence_embedding":
            return hidden
        if name.startswith("bge"):
            return hidden[:, 0, :]
        return (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)

    return embed
