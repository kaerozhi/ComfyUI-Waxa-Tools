// The project workspace: a page of its own at /waxa/projects.
//
// Nothing here reads ComfyUI's app shell, so a refresh costs a document load
// rather than a full boot. The tree is read once when a project is opened and
// written back whole after each edit; the store keeps a revision so two open
// tabs cannot quietly overwrite each other.

const T = {
    title: "Waxa 项目",
    projects: "项目",
    newProject: "新建项目",
    emptyList: "还没有项目",
    emptyHint: "项目把一集的镜头按幕、场景、片段排开，视频资产以引用方式进入时间轴。",
    untitled: "未命名项目",
    namePlaceholder: "项目名称",
    descPlaceholder: "这个项目是什么，一两句就够",
    tagsPlaceholder: "标签，用逗号分隔",
    episodes: "单集",
    structure: "分镜结构",
    resources: "资源",
    addEpisode: "添加单集",
    addAct: "添加幕",
    addScene: "添加场景",
    noEpisode: "先添加一集",
    noAct: "这一幕还没有场景",
    saved: "已保存",
    saving: "保存中…",
    saveFailed: "保存失败",
    conflict: "这个项目在别处被改过，重新打开才能继续编辑",
    reload: "重新打开",
    remove: "删除",
    confirmProject: "删除这个项目？资产本身不会被删。",
    confirmEpisode: "删除这一集和它下面的幕、场景？",
    confirmAct: "删除这一幕？",
    confirmScene: "删除这个场景？",
    clips: "片段",
    resSoon: "资源与时间轴在下一步接上：设定图、分镜图、宣传图、配音、音效、原声。",
    kinds: {
        episode: "剧集",
        movie: "电影",
        mv: "MV",
        trailer: "预告",
        special: "番外",
    },
    resKinds: {
        setting: "设定图",
        storyboard: "分镜图",
        promo: "宣传图",
        voice: "配音",
        sfx: "音效",
        ost: "原声",
    },
    counts: { episodes: "集", acts: "幕", scenes: "场景", clips: "片段", resources: "资源" },
};

const state = {
    summaries: [],
    project: null,
    episodeId: null,
    timer: 0,
    saving: false,
    dirty: false,
    status: "idle",
    message: "",
};

const root = document.getElementById("app");

// --------------------------------------------------------------------- plumbing

function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
}

async function call(path, options = {}) {
    const init = { ...options };
    if (init.json !== undefined) {
        init.method = init.method || "POST";
        init.headers = { "Content-Type": "application/json" };
        init.body = JSON.stringify(init.json);
        delete init.json;
    }
    const response = await fetch(`/api${path}`, init);
    const text = await response.text();
    let payload = null;
    try {
        payload = text ? JSON.parse(text) : null;
    } catch {
        payload = null;
    }
    if (!response.ok) {
        const error = new Error(payload?.message || payload?.error || `HTTP ${response.status}`);
        error.status = response.status;
        throw error;
    }
    return payload;
}

function uid(prefix) {
    return `${prefix}-${Math.random().toString(16).slice(2, 8)}${Date.now().toString(16).slice(-6)}`;
}

// ------------------------------------------------------------------------ state

function project() {
    return state.project;
}

function selectedEpisode() {
    const list = project()?.episodes || [];
    return list.find((item) => item.id === state.episodeId) || list[0] || null;
}

function touch() {
    state.dirty = true;
    state.status = "saving";
    paintStatus();
    window.clearTimeout(state.timer);
    state.timer = window.setTimeout(() => void save(), 600);
}

async function save() {
    const current = project();
    if (!current) return;
    if (state.saving) {
        state.dirty = true;
        return;
    }
    state.saving = true;
    state.dirty = false;
    try {
        const saved = await call("/waxa/projects/save", {
            json: { id: current.id, rev: current.rev, project: current },
        });
        current.rev = saved.rev;
        current.updated_at = saved.updated_at;
        state.status = "saved";
        state.message = "";
        const summary = state.summaries.find((item) => item.id === saved.id);
        if (summary) {
            Object.assign(summary, saved);
            summary.episodes = saved.episodes.length;
        }
        paintStatus();
        paintList();
    } catch (error) {
        state.status = error.status === 409 ? "conflict" : "error";
        state.message = error.status === 409 ? T.conflict : error.message || T.saveFailed;
        paintStatus();
    } finally {
        state.saving = false;
        if (state.dirty) touch();
    }
}

// ------------------------------------------------------------------ list column

function paintList() {
    const host = document.querySelector(".waxa-prj-list-body");
    if (!host) return;
    host.replaceChildren();
    if (!state.summaries.length) {
        host.append(element("p", "waxa-prj-hint", T.emptyList));
        return;
    }
    for (const summary of state.summaries) {
        const card = element("button", "waxa-prj-card");
        card.type = "button";
        card.dataset.id = summary.id;
        if (project()?.id === summary.id) card.classList.add("is-open");
        card.append(
            element("span", "waxa-prj-card-name", summary.name || T.untitled),
            element(
                "span",
                "waxa-prj-card-meta",
                `${summary.episodes || 0} ${T.counts.episodes} · ${summary.clips || 0} ${T.counts.clips}`,
            ),
        );
        card.addEventListener("click", () => void openProject(summary.id));
        host.append(card);
    }
}

// ------------------------------------------------------------------ status line

function paintStatus() {
    const host = document.querySelector(".waxa-prj-status");
    if (!host) return;
    host.replaceChildren();
    if (state.status === "saving") {
        host.append(element("span", "waxa-prj-dot is-busy"), element("span", null, T.saving));
        return;
    }
    if (state.status === "saved") {
        host.append(element("span", "waxa-prj-dot is-ok"), element("span", null, T.saved));
        return;
    }
    if (state.status === "conflict" || state.status === "error") {
        host.append(element("span", "waxa-prj-dot is-bad"), element("span", null, state.message));
        if (state.status === "conflict") {
            const again = element("button", "waxa-prj-link", T.reload);
            again.type = "button";
            again.addEventListener("click", () => void openProject(project()?.id));
            host.append(again);
        }
    }
}

// ----------------------------------------------------------------------- editor

function paintEditor() {
    const host = document.querySelector(".waxa-prj-main");
    if (!host) return;
    host.replaceChildren();
    const current = project();
    if (!current) {
        const empty = element("div", "waxa-prj-empty");
        empty.append(element("h2", null, T.title), element("p", null, T.emptyHint));
        host.append(empty);
        return;
    }
    host.append(paintHead(current), paintColumns(current));
    paintStatus();
}

function paintHead(current) {
    const head = element("div", "waxa-prj-head");
    const fields = element("div", "waxa-prj-fields");

    const name = element("input", "waxa-prj-name");
    name.value = current.name || "";
    name.placeholder = T.namePlaceholder;
    name.addEventListener("input", () => {
        current.name = name.value;
        const summary = state.summaries.find((item) => item.id === current.id);
        if (summary) summary.name = name.value;
        paintList();
        touch();
    });

    const desc = element("textarea", "waxa-prj-desc");
    desc.value = current.description || "";
    desc.placeholder = T.descPlaceholder;
    desc.rows = 2;
    desc.addEventListener("input", () => {
        current.description = desc.value;
        touch();
    });

    const tags = element("input", "waxa-prj-tags");
    tags.value = (current.tags || []).join(", ");
    tags.placeholder = T.tagsPlaceholder;
    tags.addEventListener("input", () => {
        current.tags = tags.value
            .split(/[,，]/)
            .map((item) => item.trim())
            .filter(Boolean);
        touch();
    });

    fields.append(name, desc, tags);

    const side = element("div", "waxa-prj-head-side");
    const status = element("div", "waxa-prj-status");
    const wipe = element("button", "waxa-prj-danger", T.remove);
    wipe.type = "button";
    wipe.addEventListener("click", async () => {
        if (!window.confirm(T.confirmProject)) return;
        try {
            await call(`/waxa/projects/delete?id=${encodeURIComponent(current.id)}`, {
                method: "POST",
            });
            state.summaries = state.summaries.filter((item) => item.id !== current.id);
            state.project = null;
            state.episodeId = null;
            paintList();
            paintEditor();
        } catch (error) {
            state.status = "error";
            state.message = error.message || T.saveFailed;
            paintStatus();
        }
    });
    side.append(status, wipe);
    head.append(fields, side);
    return head;
}

function paintColumns(current) {
    const columns = element("div", "waxa-prj-cols");
    columns.append(paintEpisodes(current), paintStructure(current), paintResources(current));
    return columns;
}

function paintEpisodes(current) {
    const column = element("section", "waxa-prj-col");
    column.append(element("h3", "waxa-prj-colhead", T.episodes));
    const body = element("div", "waxa-prj-colbody");
    const episodes = current.episodes || [];
    if (!episodes.length) body.append(element("p", "waxa-prj-hint", T.noEpisode));

    for (const episode of episodes) {
        const row = element("div", "waxa-prj-row");
        if (episode.id === selectedEpisode()?.id) row.classList.add("is-on");

        const kind = element("select", "waxa-prj-kind");
        for (const [value, label] of Object.entries(T.kinds)) {
            const option = element("option", null, label);
            option.value = value;
            if ((episode.kind || "episode") === value) option.selected = true;
            kind.append(option);
        }
        kind.addEventListener("change", () => {
            episode.kind = kind.value;
            touch();
        });

        const name = element("input", "waxa-prj-input");
        name.value = episode.name || "";
        name.placeholder = `${T.kinds[episode.kind || "episode"]} ${episode.number || ""}`.trim();
        name.addEventListener("input", () => {
            episode.name = name.value;
            touch();
        });

        const wipe = element("button", "waxa-prj-icon", "×");
        wipe.type = "button";
        wipe.title = T.remove;
        wipe.addEventListener("click", (event) => {
            event.stopPropagation();
            if (!window.confirm(T.confirmEpisode)) return;
            current.episodes = current.episodes.filter((item) => item.id !== episode.id);
            if (state.episodeId === episode.id) state.episodeId = current.episodes[0]?.id || null;
            touch();
            paintEditor();
        });

        row.addEventListener("click", () => {
            if (state.episodeId === episode.id) return;
            state.episodeId = episode.id;
            paintEditor();
        });
        row.append(kind, name, wipe);
        body.append(row);
    }

    const add = element("button", "waxa-prj-add", T.addEpisode);
    add.type = "button";
    add.addEventListener("click", () => {
        const episodes = current.episodes || (current.episodes = []);
        const episode = {
            id: uid("ep"),
            kind: "episode",
            number: episodes.filter((item) => (item.kind || "episode") === "episode").length + 1,
            name: "",
            acts: [],
        };
        episodes.push(episode);
        state.episodeId = episode.id;
        touch();
        paintEditor();
    });
    column.append(body, add);
    return column;
}

function paintStructure(current) {
    const column = element("section", "waxa-prj-col");
    column.append(element("h3", "waxa-prj-colhead", T.structure));
    const body = element("div", "waxa-prj-colbody");
    const episode = selectedEpisode();
    if (!episode) {
        body.append(element("p", "waxa-prj-hint", T.noEpisode));
        column.append(body);
        return column;
    }

    const acts = episode.acts || (episode.acts = []);
    if (!acts.length) body.append(element("p", "waxa-prj-hint", T.noAct));

    acts.forEach((act, actIndex) => {
        const block = element("div", "waxa-prj-act");
        const row = element("div", "waxa-prj-row is-act");
        row.append(element("span", "waxa-prj-tag", `幕 ${actIndex + 1}`));

        const name = element("input", "waxa-prj-input");
        name.value = act.name || "";
        name.placeholder = `第 ${actIndex + 1} 幕`;
        name.addEventListener("input", () => {
            act.name = name.value;
            touch();
        });

        const wipe = element("button", "waxa-prj-icon", "×");
        wipe.type = "button";
        wipe.title = T.remove;
        wipe.addEventListener("click", () => {
            if (!window.confirm(T.confirmAct)) return;
            episode.acts = acts.filter((item) => item.id !== act.id);
            touch();
            paintEditor();
        });
        row.append(name, wipe);

        const scenes = element("div", "waxa-prj-scenes");
        for (const [sceneIndex, scene] of (act.scenes || []).entries()) {
            const line = element("div", "waxa-prj-row is-scene");
            line.append(element("span", "waxa-prj-tag is-soft", `场景 ${sceneIndex + 1}`));
            const sceneName = element("input", "waxa-prj-input");
            sceneName.value = scene.name || "";
            sceneName.placeholder = `第 ${sceneIndex + 1} 场`;
            sceneName.addEventListener("input", () => {
                scene.name = sceneName.value;
                touch();
            });
            line.append(
                sceneName,
                element("span", "waxa-prj-count", `${(scene.clips || []).length} ${T.clips}`),
            );
            const sceneWipe = element("button", "waxa-prj-icon", "×");
            sceneWipe.type = "button";
            sceneWipe.title = T.remove;
            sceneWipe.addEventListener("click", () => {
                if (!window.confirm(T.confirmScene)) return;
                act.scenes = (act.scenes || []).filter((item) => item.id !== scene.id);
                touch();
                paintEditor();
            });
            line.append(sceneWipe);
            scenes.append(line);
        }

        const addScene = element("button", "waxa-prj-add is-soft", T.addScene);
        addScene.type = "button";
        addScene.addEventListener("click", () => {
            const list = act.scenes || (act.scenes = []);
            list.push({ id: uid("scn"), name: "", clips: [] });
            touch();
            paintEditor();
        });
        scenes.append(addScene);

        block.append(row, scenes);
        body.append(block);
    });

    const addAct = element("button", "waxa-prj-add", T.addAct);
    addAct.type = "button";
    addAct.addEventListener("click", () => {
        acts.push({ id: uid("act"), name: "", scenes: [] });
        touch();
        paintEditor();
    });
    column.append(body, addAct);
    return column;
}

function paintResources(current) {
    const column = element("section", "waxa-prj-col is-narrow");
    column.append(element("h3", "waxa-prj-colhead", T.resources));
    const body = element("div", "waxa-prj-colbody");
    const totals = {};
    for (const resource of current.resources || []) {
        totals[resource.kind] = (totals[resource.kind] || 0) + 1;
    }
    for (const [kind, label] of Object.entries(T.resKinds)) {
        const line = element("div", "waxa-prj-res");
        line.append(element("span", null, label), element("b", null, String(totals[kind] || 0)));
        body.append(line);
    }
    body.append(element("p", "waxa-prj-hint", T.resSoon));
    column.append(body);
    return column;
}

// ------------------------------------------------------------------------ shell

function paintShell() {
    root.replaceChildren();

    const header = element("header", "waxa-prj-top");
    const brand = element("div", "waxa-prj-brand");
    const back = element("a", "waxa-prj-brand-link", T.title);
    back.href = "/waxa/assets";
    brand.append(back);
    const create = element("button", "waxa-prj-primary", T.newProject);
    create.type = "button";
    create.addEventListener("click", () => void createProject());
    header.append(brand, create);

    const body = element("div", "waxa-prj-body");
    const list = element("aside", "waxa-prj-list");
    list.append(
        element("h2", "waxa-prj-listhead", T.projects),
        element("div", "waxa-prj-list-body"),
    );
    const main = element("section", "waxa-prj-main");

    body.append(list, main);
    root.append(header, body);

    paintList();
    paintEditor();
}

async function createProject() {
    try {
        const created = await call("/waxa/projects/create", {
            json: { name: "", description: "", tags: [] },
        });
        state.summaries.unshift(created);
        state.project = created;
        state.episodeId = created.episodes?.[0]?.id || null;
        state.status = "saved";
        paintList();
        paintEditor();
    } catch (error) {
        state.status = "error";
        state.message = error.message || T.saveFailed;
        paintStatus();
    }
}

async function openProject(id) {
    if (!id) return;
    window.clearTimeout(state.timer);
    state.status = "idle";
    try {
        const loaded = await call(`/waxa/projects/get?id=${encodeURIComponent(id)}`);
        state.project = loaded;
        state.episodeId = loaded.episodes?.[0]?.id || null;
        state.dirty = false;
        paintList();
        paintEditor();
    } catch (error) {
        state.status = "error";
        state.message = error.message || T.saveFailed;
        paintStatus();
    }
}

async function boot() {
    paintShell();
    try {
        const payload = await call("/waxa/projects/list");
        state.summaries = payload?.projects || [];
    } catch (error) {
        state.summaries = [];
        state.status = "error";
        state.message = error.message || T.saveFailed;
    }
    paintList();
    paintEditor();
    // Reopening the last project is what a workspace should do, but only when
    // there is exactly one: guessing among several is worse than a list.
    if (state.summaries.length === 1) await openProject(state.summaries[0].id);
}

void boot();
