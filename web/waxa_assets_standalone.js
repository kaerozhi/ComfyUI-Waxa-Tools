// Entry point for the page served at /waxa/assets.
//
// The flag is set before the shared modules are imported: they then skip
// ComfyUI's app shell entirely, which is what makes a refresh cheap. Importing
// them statically would evaluate them before this line ran.
window.__WAXA_STANDALONE__ = true;

const assets = await import("./waxa_assets_v025.js");

// Publishing hangs off the manager's context menu through window.waxaCivitai.
// Without the extension host it only needs its module and its stylesheet.
try {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = new URL("./civitai_v025.css", import.meta.url).href;
    document.head.append(stylesheet);
    await import("./civitai_publish_v025.js");
} catch (error) {
    console.warn("[waxa-assets] Civitai publish unavailable:", error);
}

await assets.bootStandalone();
