"""Model Name Extractor -- turn a UNet/diffusion-model path into folder + short name.

The rule, in one sentence: strip the extension, strip the trailing quantization
paragraph, strip whatever leading words merely repeat the folder name, then keep
the first surviving word -- unless that leaves nothing, in which case the name is
``base``.

Why this is a Python node rather than chained regex nodes: the leading-word
comparison needs both the file name and the folder name at once (``QwenImage21``
has to recognise ``qwen_image_2.1_`` as a repeat), and the empty case needs a
conditional fallback. Regex substitution sees only one string, and the WAS
"Text Find and Replace" node applies every find/replace pair in a single pass over
the original text, so a ``^``-anchored pair that strips the folder and another that
strips the family prefix silently cancel each other out.
"""

from __future__ import annotations

import re
from datetime import date as _date
from datetime import datetime as _datetime

from comfy_api.latest import io


# ---------------------------------------------------------------- tuning tables
#: Quantization / container tags peeled off the END of a name, repeatedly, until a
#: word that carries model identity is reached.
#:
#: ``pruned`` is deliberately absent: ``fl2va_pruned`` and ``fl2va`` are different
#: weights and must stay distinguishable. ``turbo`` is absent for the same reason.
TECH_TOKENS = (
    "int8", "int4", "fp8", "fp16", "bf16", "fp32", "nvfp4", "mxfp8", "awq",
    "convrot", "conv", "ema", "gguf", "safetensors", "ckpt", "bin",
    "clean", "distilled", "quantized",
)

#: A trailing tag and the separator that introduced it.
_TECH_TAIL = re.compile(
    r"[\s._-]+(?:" + "|".join(TECH_TOKENS) + r")$",
    re.IGNORECASE,
)

#: Extensions worth peeling off the end. An explicit list, because "strip after the
#: last dot" destroys a version number: ``qwen_image_2.1_turbo`` -> ``qwen_image_2``.
_EXTENSION = re.compile(
    r"\.(?:safetensors|ckpt|pt|pth|bin|gguf|onnx|engine|json)$",
    re.IGNORECASE,
)

#: Splits a name into words. Only real separators split, plus a lowercase-to-uppercase
#: seam. Digits never split a word, so ``fl2va``, ``ref2va`` and ``1300step`` stay
#: whole; the dot stays, so ``v1.3`` and ``2.1`` stay whole.
_WORD_SPLIT = re.compile(r"(?<=[a-z])(?=[A-Z])|[^A-Za-z0-9.]+")

#: Strip a dotted version down to its digits: ``2.1`` -> ``21``, ``1.5`` -> ``15``.
#: This is what lets folder ``QwenImage21`` recognise file prefix ``qwen_image_2.1_``.
_VERSION_DOTS = re.compile(r"(?<=\d)\.(?=\d)")


def _words(text: str) -> list[str]:
    """Split ``text`` into lowercase word tokens.

    ``"Minimax-h3_Singularity_v1.3"`` -> ``["minimax", "h3", "singularity", "v1.3"]``.
    """
    return [token.lower() for token in _WORD_SPLIT.split(text) if token]


def _squash(words: list[str]) -> str:
    """Join words with separators and version dots dropped.

    ``["qwen","image","2.1"]`` -> ``"qwenimage21"``, which equals
    ``_squash(["qwenimage21"])``. That equality is how a family prefix is recognised
    no matter how the folder name happens to be written.
    """
    return _VERSION_DOTS.sub("", "".join(words))


def _drop_family_prefix(name_words: list[str], folder_words: list[str]) -> list[str]:
    """Drop leading name words that merely repeat the folder name.

    Args:
        name_words: The file name's word tokens, lowercased.
        folder_words: The folder's word tokens, lowercased.

    Returns:
        The name words that remain. Empty when the file name *is* the folder name.
    """
    folder = _squash(folder_words)
    if not folder:
        return name_words

    taken = 0
    grown = ""
    for index, word in enumerate(name_words):
        grown += _VERSION_DOTS.sub("", word)
        if folder.startswith(grown):
            taken = index + 1
        else:
            break

    return name_words[taken:] if taken < len(name_words) else []


def _peel_tech(stem: str) -> str:
    """Strip trailing quantization/container tags, repeatedly."""
    while True:
        peeled = _TECH_TAIL.sub("", stem)
        if peeled == stem:
            return stem
        stem = peeled


def extract(model_path: str, fallback: str = "base") -> tuple[str, str]:
    """Read a model path into ``(folder, short name)``.

    Args:
        model_path: A relative model path as ComfyUI reports it, for example
            ``Krea2\\pornmasterv31_Krea2_Turbo.safetensors``.
        fallback: The name used when no variant word is left.

    Returns:
        The folder as written (or ``unknown``), and the short name.
    """
    text = str(model_path or "").replace("\\", "/").strip()
    if not text:
        return "unknown", fallback

    parts = [part for part in text.split("/") if part]
    file_name = parts[-1] if parts else ""
    folder = parts[-2] if len(parts) > 1 else ""

    stem = file_name
    while True:                                  # x.safetensors.safetensors is real
        peeled = _EXTENSION.sub("", stem)
        if peeled == stem:
            break
        stem = peeled

    stem = _peel_tech(stem)
    name_words = _words(stem)
    remaining = _drop_family_prefix(name_words, _words(folder)) if folder else name_words
    if not remaining:
        return folder or "unknown", fallback

    return folder or "unknown", "_".join(remaining)


def render_date(pattern: str, now=None) -> str:
    """Turn a strftime pattern into the middle folder of the prefix.

    Args:
        pattern: A ``strftime`` pattern such as ``%Y-%m``, a literal folder name, or
            empty for today as ``YYYY-MM-DD``.
        now: A ``datetime`` to format, or None for the current local time. Passed in
            so a test can pin the clock.

    Returns:
        The folder name. A pattern with no ``%`` in it comes back unchanged, which is
        how a fixed folder is spelled.
    """
    text = str(pattern or "").strip()
    if not text:
        text = "%Y-%m-%d"
    if "%" not in text:
        return text

    moment = now or _datetime.now()
    try:
        rendered = moment.strftime(text)
    except (ValueError, TypeError):
        # A malformed pattern should not take the run down; fall back to the default.
        return moment.strftime("%Y-%m-%d")
    return rendered or moment.strftime("%Y-%m-%d")


def build_prefix(model_path: str, shorten: str = "yes", fallback: str = "base",
                 date_pattern: str = "", now=None) -> str:
    """Build the full save prefix: ``<folder>/<date>/<name>``.

    Args:
        model_path: The model path as the loader reports it.
        shorten: ``"yes"`` to keep only the first surviving word.
        fallback: The name used when no variant word is left.
        date_pattern: What goes in the middle, see :func:`render_date`.
        now: A pinned clock for tests.

    Returns:
        A prefix with no trailing separator, ready for SaveImage, which appends
        ``_00001_`` and turns the slashes into subfolders.
    """
    folder, name = extract(model_path, fallback)

    if shorten == "yes" and "_" in name and name != fallback:
        # The first surviving word is the variant label; the rest is layer, step and
        # version noise: "pornmasterv31_krea2_turbo" -> "pornmasterv31".
        name = name.split("_", 1)[0]

    return f"{folder}/{render_date(date_pattern, now)}/{name}"


class ModelNameExtractor(io.ComfyNode):
    """Turn a model path into its folder and a short variant name."""

    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id="WaxaModelNameExtractor",
            display_name="Model Name Extractor",
            category="Waxa Tools",
            description=(
                "Read a UNet path such as 'Krea2/pornmasterv31_Krea2_Turbo.safetensors' "
                "into the folder 'Krea2' and the short name 'pornmasterv31'. Leading words "
                "that repeat the folder name are dropped, so "
                "'MinimaxH3/minimax_h3_fl2va_pruned_int8_convrot' gives 'fl2va_pruned', and "
                "a file that is nothing but its family name gives 'base'."
            ),
            search_aliases=[
                "Model Name Extractor",
                "model name",
                "model path",
                "filename from model",
                "unet name",
            ],
            inputs=[
                io.String.Input(
                    "model_path",
                    default="",
                    multiline=False,
                    tooltip=(
                        "The model path as the UNet loader reports it: "
                        "'Krea2\\\\pornmasterv31_Krea2_Turbo.safetensors'. Wire the "
                        "'filename' output of 'UNet loader with Name (Image Saver)', or "
                        "the value read by 'WidgetToString'."
                    ),
                ),
                io.Combo.Input(
                    "shorten",
                    options=["yes", "no"],
                    default="yes",
                    tooltip=(
                        "'yes' keeps only the first word after the family prefix is "
                        "dropped, so 'pornmasterv31_krea2_turbo' becomes 'pornmasterv31'. "
                        "'no' keeps every surviving word, which is what you want when "
                        "several models in one folder share a first word: 'Moody-Krea-Mix-"
                        "v5' and 'Moody-Mix-premium' both start with 'Moody'."
                    ),
                ),
                io.String.Input(
                    "fallback_name",
                    default="base",
                    multiline=False,
                    tooltip=(
                        "Used when no variant word is left, as for a model that is only "
                        "its family name plus a quantization tag."
                    ),
                ),
                io.String.Input(
                    "date",
                    default="",
                    multiline=False,
                    tooltip=(
                        "The middle folder of the prefix. Empty means the day the graph "
                        "runs, as 2026-10-17. Type any strftime pattern to change it: "
                        "'%Y-%m' gives 2026-10, '%Y-%m-%d_%H%M' adds the time. A fixed "
                        "string puts every run in that one folder."
                    ),
                ),
            ],
            outputs=[
                io.String.Output(
                    display_name="filename_prefix",
                    tooltip=(
                        "The save prefix, ready for SaveImage or Image Saver: "
                        "'Krea2/2026-10-17/pornmasterv31'. SaveImage turns the slashes "
                        "into subfolders and appends '_00001_' itself."
                    ),
                ),
            ],
        )

    @classmethod
    def execute(
        cls, model_path: str, shorten: str, fallback_name: str, date: str
    ) -> io.NodeOutput:
        # SaveImage reads the leading components as subfolders and creates them, so the
        # whole prefix wires straight in with no join node: the model's own folder, then
        # the date, then the name.
        return io.NodeOutput(build_prefix(model_path, shorten, fallback_name, date))


#: What ComfyUI's node list is built from. The key is the node id declared in the
#: schema, which has to match or the node appears under the wrong name.
NODES = {"WaxaModelNameExtractor": ModelNameExtractor}
DISPLAY_NAMES = {"WaxaModelNameExtractor": "Model Name Extractor"}
