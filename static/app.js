/* Garmin IMG Preview Viewer — Zero-dependency HTML5 Canvas Renderer
 * Supports:
 * - Fenix 8 (454x454 circular AMOLED) + Chrome-like Desktop Browser + Split Sync modes
 * - 5-layer draw-priority compositing + TYP polygon draw order
 * - Day / Night AMOLED color & bitmap switching
 * - TYP 32x32 polygon patterns, 32xH line patterns (solid/dash/stripes/bitmap), POI icons
 * - CP932 & UTF-8 Japanese label rendering with collision avoidance
 * - Click-to-inspect primitives, TRE subdivision grid, omnibar label search & file reload
 */
"use strict";

(() => {
  function detectInitialLang() {
    try {
      const saved = localStorage.getItem("garmin_viewer_lang");
      if (saved === "ja" || saved === "en") return saved;
    } catch (_) {}
    return (navigator.language || "ja").toLowerCase().startsWith("ja") ? "ja" : "en";
  }

  // ===== UI Localization (JA / EN) =====
  const I18N = {
    ja: {
      newTabTitle: "新しいタブで別の .img を開く (Ctrl+T)",
      perfTitle: "パース / クエリ時間",
      navBack: "前の表示位置に戻る (Alt+←)",
      navForward: "次の表示位置に進む (Alt+→)",
      navReload: ".img をディスクから再読み込み (R)",
      navHome: "地図全体を表示 (0)",
      omnibarPlaceholder: "地名検索（例: 霞沢岳 / 鎌倉）または 緯度,経度（例: 36.208, 137.686）...",
      clear: "クリア",
      modeBrowser: "🗺 Web地図",
      modeBrowserTitle: "地理院地図Web風の四角い地図ビュー (1)",
      modeFenix: "⌚ Fenix 8",
      modeFenixTitle: "Garmin Fenix 8 (454×454 円形 AMOLED) (2)",
      modeSplit: "◫ 2画面",
      modeSplitTitle: "Web地図 + Fenix 8 同期2画面表示 (3)",
      syncView: "位置同期",
      syncViewTitle: "別 .img に切り替えても表示エリア・縮尺を保持（範囲外は自動調整） (S)",
      themeTitle: "Day / Night 切替 (D)",
      openBtn: "📂 開く",
      openBtnTitle: "ローカルの .img ファイルを開く（ドラッグ＆ドロップ対応）",
      inspectorTitle: "インスペクタパネル切替 (I)",
      refreshFilesTitle: "フォルダ内の .img 一覧を再スキャン",
      selectImgTitle: "表示する .img ファイルを選択",
      wmLayers: "🗂 レイヤー",
      wmLayersTitle: "Draw-Priority レイヤー ON/OFF",
      wmZenEnter: "⛶ 地図のみ",
      wmZenExit: "✕ 通常表示",
      wmZenTitle: "上部バーを隠して純粋な地図ボックス表示にする (F)",
      zoomIn: "ズームイン (+)",
      zoomOut: "ズームアウト (-)",
      crosshairTitle: "中心十字線 ON/OFF",
      toFenixTitle: "Fenix 8 円形モードへ切替",
      levelBadgeTitle: "クリックで最精細(24b)/自動を切替",
      watchRealSize: "実寸風",
      watchRealSizeTitle: "実機サイズ感に近い縮小表示 (約55%)",
      watch75Title: "75%表示",
      watch100Title: "実ピクセル 1:1 (454×454 CSS px)",
      watch125Title: "1.25倍拡大表示",
      hwLight: "LIGHT: Day / Night 切替",
      hwUp: "UP·MENU: ズームイン (+)",
      hwDown: "DOWN: ズームアウト (-)",
      hwStart: "START·STOP: HUD / 中央リセット",
      hwBack: "BACK·LAP: 全体表示にリセット",
      fenixHint: "ドラッグでパン / ホイールでズーム / クリックで地物インスペクト / 側面ボタン操作対応",
      loadingMap: "地図データを読み込み中...",
      loadingFile: "読み込み中: {name}",
      loadingMetaSub: "FAT・TYP・タイルヘッダを解析しています...",
      dropTitle: ".img ファイルをドロップしてプレビュー",
      dropSub: "mkgmap 生成の非暗号化 gmapsupp.img（TRE/RGN/LBL/TYP）対応",
      secLayers: "Draw-Priority レイヤー",
      allOn: "全ON",
      allOff: "全OFF",
      secBits: "TRE ズームレベル (bits)",
      secLineScale: "線幅スケール (Fenix 8 DPI 補正)",
      lsAutoTitle: "Web地図は Bitmap 0.5×（ベース風）、Fenix 8 は Vector 2.0×（実機準拠）",
      lsFenixTitle: "Fenix 8 実機挙動: ベクタ線 2.0× / ビットマップ線 1.0×",
      lsBmpTitle: "Web スリム表示: ベクタ線 1.0× / ビットマップ線 0.5×",
      lsRawTitle: "無補正 (1:1): ベクタ線 1.0× / ビットマップ線 1.0×",
      secOptions: "表示オプション",
      optLabels: "地図ラベル描画 (CP932 / UTF-8 / CP1252)",
      optIcons: "TYP POI アイコン描画",
      optPatterns: "TYP ビットマップパターン（湿地・崖・鉄道等）",
      optContourMeters: "等高線ラベルをメートル換算表示 (ft → m)",
      optHud: "Fenix 8 HUD（方位・スケール・照準）",
      optWatchRing: "Browser画面に 454px 円形ガイド枠を表示",
      optSubdivs: "TRE Subdivision 分割グリッドを表示 (G)",
      optNoLabel: "NoLabel 設定のラベルも強制表示（デバッグ）",
      secStats: "現在のビューポート統計",
      secInspect: "クリック地点の Garmin 地物",
      inspectEmpty: "地図上をクリックすると、その位置にある Point / Polyline / Polygon の Type ID・Draw Priority・TYP定義・LBL文字列を表示します。",
      inspectCount: "📍 {lat}, {lon} ({count}件)",
      inspectNoHits: "この位置にヒットする地物がありませんでした。",
      typUndefined: "(TYP未定義)",
      typSearchPlaceholder: "TYP フィルタ (例: 0x10101, 建物, 湿地, 神社)...",
      clearHighlight: "強調解除",
      secImgMeta: "IMG コンテナ情報",
      secSubfiles: "内蔵サブファイル (FAT)",
      subfileSummary: "種別サマリー (計 {total} ファイル)",
      subfileListHead: "個別一覧{limit}",
      subfileListLimit: " (先頭 {shown} 件)",
      statusShortcuts: "Shortcuts: [1/2/3] Mode · [S] 位置同期 · [F] 地図のみ · [D] Day/Night · [R] Reload · [L] JP/EN",
      modalNewTab: "新しいタブで .img を開く",
      overviewBanner: "広域オーバービュー ({tiles} タイル) — ズームインまたはダブルクリックで詳細表示",
      tabClose: "タブを閉じる",
      bookmarkTitle: "{path} ({size}) — クリックで開く / 中クリックで新タブ",
      omniJump: "📍 座標へ移動: {lat}, {lon}",
      omniNoMatch: "「{q}」に一致するラベルが見つかりません",
      noImgFiles: ".img が見つかりません — 画面へドラッグ＆ドロップ、または「📂 開く」で開けます",
      syncOn: "🔗 位置同期 ON（.img 切替時にエリア・縮尺を保持）",
      syncOff: "位置同期 OFF（各タブ独立）",
      noMapLoaded: "地図が読み込まれていません。",
      selectOrDrop: ".img ファイルを選択、またはここへドラッグ＆ドロップ",
      langChanged: "表示言語を日本語に切り替えました",
    },
    en: {
      newTabTitle: "Open another .img in a new tab (Ctrl+T)",
      perfTitle: "Parse / query time",
      navBack: "Back to previous view (Alt+←)",
      navForward: "Forward to next view (Alt+→)",
      navReload: "Reload .img from disk (R)",
      navHome: "Fit full map extent (0)",
      omnibarPlaceholder: "Search labels (e.g. Kamikochi / Kamakura) or lat,lon (e.g. 36.208, 137.686)...",
      clear: "Clear",
      modeBrowser: "🗺 Web Map",
      modeBrowserTitle: "GSI-style rectangular Web Map view (1)",
      modeFenix: "⌚ Fenix 8",
      modeFenixTitle: "Garmin Fenix 8 (454×454 circular AMOLED) (2)",
      modeSplit: "◫ Split",
      modeSplitTitle: "Synchronized Web Map + Fenix 8 split view (3)",
      syncView: "Sync View",
      syncViewTitle: "Preserve center coordinates and zoom when switching between .img files (S)",
      themeTitle: "Toggle Day / Night theme (D)",
      openBtn: "📂 Open",
      openBtnTitle: "Open a local .img file (drag & drop supported)",
      inspectorTitle: "Toggle Inspector drawer (I)",
      refreshFilesTitle: "Rescan folders for .img files",
      selectImgTitle: "Select .img file to display",
      wmLayers: "🗂 Layers",
      wmLayersTitle: "Toggle Draw-Priority layers",
      wmZenEnter: "⛶ Map Only",
      wmZenExit: "✕ Exit Full",
      wmZenTitle: "Hide top chrome for full-bleed map box (F)",
      zoomIn: "Zoom in (+)",
      zoomOut: "Zoom out (-)",
      crosshairTitle: "Toggle center crosshair",
      toFenixTitle: "Switch to Fenix 8 watch mode",
      levelBadgeTitle: "Click to toggle finest (24b) / Auto level",
      watchRealSize: "Life-size",
      watchRealSizeTitle: "Scaled close to physical watch size (~55%)",
      watch75Title: "75% scale",
      watch100Title: "1:1 native pixels (454×454 CSS px)",
      watch125Title: "1.25× enlarged view",
      hwLight: "LIGHT: Toggle Day / Night",
      hwUp: "UP·MENU: Zoom in (+)",
      hwDown: "DOWN: Zoom out (-)",
      hwStart: "START·STOP: Toggle HUD",
      hwBack: "BACK·LAP: Reset to full extent",
      fenixHint: "Drag to pan · Wheel to zoom · Click to inspect features · Side buttons interactive",
      loadingMap: "Loading map data...",
      loadingFile: "Loading: {name}",
      loadingMetaSub: "Parsing FAT, TYP styles, and tile headers...",
      dropTitle: "Drop a .img file to preview",
      dropSub: "Supports unencrypted mkgmap gmapsupp.img (TRE/RGN/LBL/NET/TYP)",
      secLayers: "Draw-Priority Layers",
      allOn: "All ON",
      allOff: "All OFF",
      secBits: "TRE Zoom Level (bits)",
      secLineScale: "Line Width Scale (Fenix 8 DPI)",
      lsAutoTitle: "Web Map uses Bitmap 0.5× (slim); Fenix 8 uses Vector 2.0× (device-accurate)",
      lsFenixTitle: "Fenix 8 hardware scaling: Vector 2.0× / Bitmap 1.0×",
      lsBmpTitle: "Web slim scaling: Vector 1.0× / Bitmap 0.5×",
      lsRawTitle: "Unscaled (1:1): Vector 1.0× / Bitmap 1.0×",
      secOptions: "Display Options",
      optLabels: "Map Labels (CP932 / UTF-8 / CP1252)",
      optIcons: "TYP POI Icons",
      optPatterns: "TYP Bitmap Patterns (wetlands, cliffs, rail)",
      optContourMeters: "Convert Contour Labels to Meters (ft → m)",
      optHud: "Fenix 8 HUD (north, scale, crosshair)",
      optWatchRing: "Show 454px Circular Watch Guide in Web Map",
      optSubdivs: "Show TRE Subdivision Grid (G)",
      optNoLabel: "Force Show NoLabel Text (Debug)",
      secStats: "Viewport Stats",
      secInspect: "Inspected Garmin Features",
      inspectEmpty: "Click anywhere on the map to inspect Point / Polyline / Polygon Type ID, Draw Priority, TYP style, and LBL text.",
      inspectCount: "📍 {lat}, {lon} ({count} hit(s))",
      inspectNoHits: "No features matched at this location.",
      typUndefined: "(Undefined in TYP)",
      typSearchPlaceholder: "Filter TYP (e.g. 0x10101, water, bridge, shrine)...",
      clearHighlight: "Clear Highlight",
      secImgMeta: "IMG Container Info",
      secSubfiles: "Embedded Subfiles (FAT)",
      subfileSummary: "Summary by type ({total} files total)",
      subfileListHead: "Subfile list{limit}",
      subfileListLimit: " (first {shown})",
      statusShortcuts: "Shortcuts: [1/2/3] Mode · [S] Sync View · [F] Map Only · [D] Day/Night · [R] Reload · [L] JP/EN",
      modalNewTab: "Open .img in New Tab",
      overviewBanner: "Wide Overview ({tiles} tiles) — Zoom in or double-click for detailed view",
      tabClose: "Close tab",
      bookmarkTitle: "{path} ({size}) — Click to open / Middle-click for new tab",
      omniJump: "📍 Jump to coordinates: {lat}, {lon}",
      omniNoMatch: "No labels matching \"{q}\"",
      noImgFiles: "No .img files found — drag & drop a .img file or click \"📂 Open\"",
      syncOn: "🔗 Sync View ON (preserves area & zoom across .img switches)",
      syncOff: "Sync View OFF (independent tabs)",
      noMapLoaded: "No map loaded.",
      selectOrDrop: "Select or drop a Garmin .img file",
      langChanged: "Switched UI language to English",
    },
  };

  // ===== State =====
  const state = {
    lang: detectInitialLang(),
    files: [],
    tabs: [],
    activeTabId: null,
    nextTabId: 1,
    viewMode: "browser", // 'browser' (GSI Web Map) | 'fenix8' | 'split'
    watchScale: 1,
    lineScaleMode: "auto", // 'auto' | 'fenix2x' | 'bmp05x' | 'raw'
    syncView: true, // Preserve camera (lon/lat/scale) when switching between overlapping .img tabs
    zenMode: false,
    showCrosshair: true,
    typFilterKind: "all",
    typSearch: "",
    options: {
      labels: true,
      icons: true,
      patterns: true,
      contourMeters: true,
      hud: true,
      watchRing: false,
      subdivs: false,
      showNoLabel: false,
    },
  };

  // Contour standard polyline types (Garmin 0x20 minor, 0x21 intermediate, 0x22 major)
  const CONTOUR_TYPES = new Set(["0x20", "0x21", "0x22"]);

  // ===== DOM References =====
  const $ = (id) => document.getElementById(id);
  const elTabs = $("tabs-container");
  const elBookmarks = $("bookmarks-list");
  const elOmnibar = $("omnibar");
  const elOmniClear = $("btn-omnibar-clear");
  const elOmniDrop = $("omnibar-dropdown");
  const elStage = $("map-stage");
  const elBrowserCanvas = $("browser-canvas");
  const elFenixCanvas = $("fenix-canvas");
  const elFenixRig = $("fenix-watch-rig");
  const elFenixHud = $("fenix-hud");
  const elDrawer = $("inspector-drawer");
  const elDropOverlay = $("drop-overlay");
  const elMapLoading = $("map-loading");
  const elLoadingTitle = $("loading-title");
  const elLoadingSub = $("loading-sub");
  const elFileModal = $("file-modal");
  const elModalFiles = $("modal-files-list");

  const browserCtx = elBrowserCanvas.getContext("2d");
  const fenixCtx = elFenixCanvas.getContext("2d");

  // ===== Utility Helpers =====
  function t(key, vars = null) {
    const dict = I18N[state.lang] || I18N.ja;
    let s = dict[key] ?? I18N.ja[key] ?? key;
    if (vars) {
      for (const [k, v] of Object.entries(vars)) {
        s = s.replaceAll(`{${k}}`, String(v));
      }
    }
    return s;
  }

  function applyI18n() {
    document.documentElement.lang = state.lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.title = t(el.dataset.i18nTitle);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.placeholder = t(el.dataset.i18nPlaceholder);
    });
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.lang === state.lang);
    });
    const zenBtn = $("btn-wm-zen");
    if (zenBtn) {
      zenBtn.textContent = state.zenMode ? t("wmZenExit") : t("wmZenEnter");
    }
    renderTabs();
    renderBookmarks();
    syncUIForActiveTab();
    renderAllCanvases();
  }

  function setLang(lang) {
    const next = lang === "en" ? "en" : "ja";
    if (state.lang === next) return;
    state.lang = next;
    try {
      localStorage.setItem("garmin_viewer_lang", next);
    } catch (_) {}
    applyI18n();
    setStatus(t("langChanged"));
  }

  function fmtBytes(n) {
    if (n < 1024) return `${n} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
    if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
    return `${(n / (1024 * 1024 * 1024)).toFixed(2)} GB`;
  }

  function loadImage(dataUrl) {
    return new Promise((resolve) => {
      if (!dataUrl) return resolve(null);
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = dataUrl;
    });
  }

  function getActiveTab() {
    return state.tabs.find((t) => t.id === state.activeTabId) || null;
  }

  function chooseBitsForScale(pxPerDegLat, availableBits) {
    if (!availableBits || !availableBits.length) return 24;
    // Choose TRE bits so 1 Garmin grid step stays sub-pixel / smooth on screen:
    // bits=24 (~2.4m), 22 (~9.5m), 20 (~38m), 18 (~153m), 17 (~305m)
    const mPerPx = 111320 / Math.max(pxPerDegLat, 1);
    let desired = 24;
    if (mPerPx > 450) desired = 17;
    else if (mPerPx > 170) desired = 18;
    else if (mPerPx > 55) desired = 20;
    else if (mPerPx > 16) desired = 22;
    else desired = 24;
    // Pick nearest available bits >= desired if possible, else highest available
    let best = availableBits[availableBits.length - 1];
    for (const b of availableBits) {
      if (b >= desired) {
        best = b;
        break;
      }
    }
    return best;
  }

  function computeScaleBar(pxPerDegLat, maxPx = 88) {
    const mPerPx = 111320 / Math.max(pxPerDegLat, 1);
    const nice = [10, 20, 30, 50, 100, 200, 300, 500, 1000, 2000, 3000, 5000, 10000, 20000];
    let bestM = nice[0];
    for (const m of nice) {
      if (m / mPerPx <= maxPx) bestM = m;
    }
    const widthPx = Math.max(20, Math.round(bestM / mPerPx));
    const text = bestM >= 1000 ? `${bestM / 1000} km` : `${bestM} m`;
    return { widthPx, text };
  }

  function formatContourLabel(rawText) {
    if (!state.options.contourMeters) return rawText;
    if (/^\d+(\.\d+)?$/.test(rawText.trim())) {
      const ft = parseFloat(rawText);
      const m = Math.round((ft * 0.3048) / 5) * 5;
      return `${m}m`;
    }
    return rawText;
  }

  // ===== Loading Overlay Helper =====
  let loadingDelayTimer = null;

  function updateLoadingUI(tab) {
    if (loadingDelayTimer) {
      clearTimeout(loadingDelayTimer);
      loadingDelayTimer = null;
    }
    const active = getActiveTab();
    if (!active || (tab && tab.id !== active.id)) {
      if (!active) elMapLoading.classList.add("hidden");
      return;
    }
    if (!active.loadingState) {
      elMapLoading.classList.add("hidden");
      return;
    }
    const { title, sub, subtle, immediate } = active.loadingState;
    const show = () => {
      const cur = getActiveTab();
      if (!cur || !cur.loadingState) return;
      elLoadingTitle.textContent = cur.loadingState.title;
      elLoadingSub.textContent = cur.loadingState.sub || "";
      elMapLoading.classList.toggle("mode-subtle", !!cur.loadingState.subtle);
      elMapLoading.classList.remove("hidden");
    };
    if (immediate) {
      show();
    } else {
      // Delay subtle indicator slightly so fast (<120ms) queries never flicker
      loadingDelayTimer = setTimeout(show, 120);
    }
  }

  function setTabLoading(tab, title, sub = "", subtle = false, immediate = true) {
    tab.loadingState = title ? { title, sub, subtle, immediate } : null;
    updateLoadingUI(tab);
  }

  // ===== Tab Lifecycle & Asset Preparation =====
  function isCameraInsideBbox(lon, lat, bbox, margin = 0.02) {
    if (!bbox || bbox.length < 4) return false;
    return (
      lon >= bbox[0] - margin &&
      lon <= bbox[2] + margin &&
      lat >= bbox[1] - margin &&
      lat <= bbox[3] + margin
    );
  }

  function applyCameraIfInBbox(targetTab, srcCam) {
    if (!state.syncView || !srcCam || !targetTab || !targetTab.meta) return false;
    if (!isCameraInsideBbox(srcCam.lon, srcCam.lat, targetTab.meta.bbox)) return false;
    targetTab.centerLon = srcCam.lon;
    targetTab.centerLat = srcCam.lat;
    targetTab.pxPerDegLat = srcCam.scale;
    return true;
  }

  function activateTab(targetTab) {
    if (!targetTab) return;
    const prevTab = getActiveTab();
    const prevCam = prevTab && prevTab.meta
      ? { lon: prevTab.centerLon, lat: prevTab.centerLat, scale: prevTab.pxPerDegLat }
      : null;

    state.activeTabId = targetTab.id;
    let synced = false;
    if (prevTab && prevTab.id !== targetTab.id && prevCam) {
      synced = applyCameraIfInBbox(targetTab, prevCam);
    }

    renderTabs();
    renderBookmarks();
    syncUIForActiveTab();
    renderAllCanvases();
    if (synced && needsFeatureRefetch(targetTab)) {
      fetchFeaturesForTab(targetTab, true);
    }
  }

  function createTab(fileInfo) {
    const prevTab = getActiveTab();
    const pendingSyncCamera =
      state.syncView && prevTab && prevTab.meta
        ? { lon: prevTab.centerLon, lat: prevTab.centerLat, scale: prevTab.pxPerDegLat }
        : null;

    const tab = {
      id: state.nextTabId++,
      fileKey: fileInfo.key,
      fileName: fileInfo.name,
      meta: null,
      pendingSyncCamera,
      assets: {
        polyPatternsDay: new Map(),
        polyPatternsNight: new Map(),
        lineImgsDay: new Map(),
        lineImgsNight: new Map(),
        pointImgsDay: new Map(),
        pointImgsNight: new Map(),
      },
      theme: prevTab ? prevTab.theme : "day", // inherit Day/Night when opening for comparison
      centerLon: 137.6868,
      centerLat: 36.2083,
      pxPerDegLat: 16000,
      lockedBits: null, // null = auto
      layerVisible: new Map(), // priority -> bool
      highlightedType: null,
      features: null,
      fetchedBbox: null,
      fetchedBits: null,
      fetchedSubdivs: false,
      fetchToken: 0,
      fetchTimer: null,
      loadingState: null,
      history: [],
      historyIdx: -1,
      lastInspect: null,
    };
    state.tabs.push(tab);
    state.activeTabId = tab.id;
    renderTabs();
    renderBookmarks();
    loadTabMeta(tab, false);
    return tab;
  }

  function closeTab(tabId) {
    const idx = state.tabs.findIndex((t) => t.id === tabId);
    if (idx === -1) return;
    state.tabs.splice(idx, 1);
    if (state.activeTabId === tabId) {
      const next = state.tabs[Math.min(idx, state.tabs.length - 1)] || null;
      state.activeTabId = next ? next.id : null;
    }
    renderTabs();
    renderBookmarks();
    syncUIForActiveTab();
    renderAllCanvases();
  }

  async function prepareTypAssets(tab) {
    const typ = tab.meta.typ;
    const jobs = [];

    for (const [tKey, pg] of Object.entries(typ.polygons || {})) {
      if (pg.dayPattern) {
        jobs.push(loadImage(pg.dayPattern).then((img) => img && tab.assets.polyPatternsDay.set(tKey, img)));
      }
      if (pg.nightPattern) {
        jobs.push(loadImage(pg.nightPattern).then((img) => img && tab.assets.polyPatternsNight.set(tKey, img)));
      }
    }
    for (const [tKey, ln] of Object.entries(typ.lines || {})) {
      if (ln.dayPattern) {
        jobs.push(loadImage(ln.dayPattern).then((img) => img && tab.assets.lineImgsDay.set(tKey, img)));
      }
      if (ln.nightPattern) {
        jobs.push(loadImage(ln.nightPattern).then((img) => img && tab.assets.lineImgsNight.set(tKey, img)));
      }
    }
    for (const [tKey, pt] of Object.entries(typ.points || {})) {
      if (pt.dayIcon) {
        jobs.push(loadImage(pt.dayIcon).then((img) => img && tab.assets.pointImgsDay.set(tKey, img)));
      }
      if (pt.nightIcon) {
        jobs.push(loadImage(pt.nightIcon).then((img) => img && tab.assets.pointImgsNight.set(tKey, img)));
      }
    }
    await Promise.all(jobs);
  }

  async function loadTabMeta(tab, forceReload = false) {
    setStatus(`Loading ${tab.fileName}...`);
    setTabLoading(tab, t("loadingFile", { name: tab.fileName }), t("loadingMetaSub"), false, true);
    try {
      const url = `/api/map/meta?file=${encodeURIComponent(tab.fileKey)}&reload=${forceReload ? 1 : 0}`;
      const res = await fetch(url);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);

      const wasLoaded = !!tab.meta;
      tab.meta = data;
      tab.fileName = data.filename || tab.fileName;

      // Preserve existing layer toggles on reload; default all visible on first load
      for (const ly of data.layers) {
        if (!tab.layerVisible.has(ly.priority)) {
          tab.layerVisible.set(ly.priority, true);
        }
      }

      if (!wasLoaded) {
        const synced = applyCameraIfInBbox(tab, tab.pendingSyncCamera);
        tab.pendingSyncCamera = null;
        if (!synced) {
          fitTabToBbox(tab, false, true);
        }
        pushHistory(tab);
      }

      tab.assets.polyPatternsDay.clear();
      tab.assets.polyPatternsNight.clear();
      tab.assets.lineImgsDay.clear();
      tab.assets.lineImgsNight.clear();
      tab.assets.pointImgsDay.clear();
      tab.assets.pointImgsNight.clear();
      await prepareTypAssets(tab);

      tab.fetchedBbox = null;
      tab.fetchedBits = null;
      $("status-perf").textContent = `Meta ${data.loadMs} ms`;

      if (tab.id === state.activeTabId) {
        renderTabs();
        syncUIForActiveTab();
      }
      await fetchFeaturesForTab(tab, true);
    } catch (err) {
      setTabLoading(tab, null);
      setStatus(`Error: ${err.message}`);
    }
  }

  function fitTabToBbox(tab, recordHistory = true, smartInitial = false) {
    if (!tab.meta) return;
    const [w, s, e, n] = tab.meta.bbox;

    // For huge nationwide multi-GB maps (> 64 tiles), start at a crisp regional zoom
    // so vector detail renders immediately instead of landing in zoomed-out overview mode.
    if (smartInitial && tab.meta.tileCount > 64) {
      let lon = (w + e) / 2;
      let lat = (s + n) / 2;
      // If Tokyo is inside the map extent, start near central Tokyo; else use median tile center
      if (w <= 139.767 && 139.767 <= e && s <= 35.681 && 35.681 <= n) {
        lon = 139.7671;
        lat = 35.6812;
      } else if (tab.meta.tileFootprint && tab.meta.tileFootprint.length) {
        const fp = tab.meta.tileFootprint;
        const mid = fp[fp.length >> 1];
        lon = (mid[0] + mid[2]) / 2;
        lat = (mid[1] + mid[3]) / 2;
      }
      tab.centerLon = lon;
      tab.centerLat = lat;
      tab.pxPerDegLat = 6000;
      if (recordHistory) pushHistory(tab);
      return;
    }

    tab.centerLon = (w + e) / 2;
    tab.centerLat = (s + n) / 2;
    const cosLat = Math.cos((tab.centerLat * Math.PI) / 180);
    const refSize = state.viewMode === "browser"
      ? Math.min(elBrowserCanvas.clientWidth || 800, elBrowserCanvas.clientHeight || 600)
      : 454;
    const spanLat = Math.max(n - s, 0.005);
    const spanLonAdj = Math.max((e - w) * cosLat, 0.005);
    tab.pxPerDegLat = Math.max(15, (refSize * 0.92) / Math.max(spanLat, spanLonAdj));
    if (recordHistory) pushHistory(tab);
  }

  function pushHistory(tab) {
    const snap = {
      lon: tab.centerLon,
      lat: tab.centerLat,
      scale: tab.pxPerDegLat,
    };
    const cur = tab.history[tab.historyIdx];
    if (cur && Math.abs(cur.lon - snap.lon) < 1e-6 && Math.abs(cur.lat - snap.lat) < 1e-6 && Math.abs(cur.scale - snap.scale) < 1) {
      return;
    }
    tab.history = tab.history.slice(0, tab.historyIdx + 1);
    tab.history.push(snap);
    if (tab.history.length > 50) tab.history.shift();
    tab.historyIdx = tab.history.length - 1;
    updateNavButtons();
  }

  function getActiveViewportBbox(tab, padFactor = 1.65) {
    let wPx = 454;
    let hPx = 454;
    if (state.viewMode === "browser" || state.viewMode === "split") {
      wPx = Math.max(wPx, elBrowserCanvas.clientWidth || 800);
      hPx = Math.max(hPx, elBrowserCanvas.clientHeight || 600);
    }
    const cosLat = Math.cos((tab.centerLat * Math.PI) / 180);
    const halfLat = ((hPx / 2) / tab.pxPerDegLat) * padFactor;
    const halfLon = ((wPx / 2) / (tab.pxPerDegLat * cosLat)) * padFactor;
    return [
      tab.centerLon - halfLon,
      tab.centerLat - halfLat,
      tab.centerLon + halfLon,
      tab.centerLat + halfLat,
    ];
  }

  function needsFeatureRefetch(tab) {
    if (!tab.meta || !tab.features || !tab.fetchedBbox) return true;
    const desiredBits = tab.lockedBits ?? chooseBitsForScale(tab.pxPerDegLat, tab.meta.availableBits);
    if (desiredBits !== tab.fetchedBits) return true;
    if (state.options.subdivs && !tab.fetchedSubdivs) return true;

    const vis = getActiveViewportBbox(tab, 1.05);
    const fb = tab.fetchedBbox;
    // Refetch if visible area exits fetched bbox
    if (vis[0] < fb[0] || vis[1] < fb[1] || vis[2] > fb[2] || vis[3] > fb[3]) {
      return true;
    }
    return false;
  }

  function scheduleFeatureFetch(tab, delayMs = 90) {
    if (tab.fetchTimer) clearTimeout(tab.fetchTimer);
    tab.fetchTimer = setTimeout(() => {
      if (needsFeatureRefetch(tab)) {
        fetchFeaturesForTab(tab, false);
      }
    }, delayMs);
  }

  async function fetchFeaturesForTab(tab, immediate = false) {
    if (!tab.meta) return;
    const token = ++tab.fetchToken;
    const desiredBits = tab.lockedBits ?? chooseBitsForScale(tab.pxPerDegLat, tab.meta.availableBits);
    const visBbox = getActiveViewportBbox(tab, 1.0);
    const fb = tab.fetchedBbox;
    const overlapsExisting =
      !!tab.features &&
      !tab.features.overviewOnly &&
      !!fb &&
      !(fb[2] < visBbox[0] || fb[0] > visBbox[2] || fb[3] < visBbox[1] || fb[1] > visBbox[3]);
    setTabLoading(
      tab,
      overlapsExisting ? t("loadingMap") : t("loadingFile", { name: tab.fileName }),
      `bits ${desiredBits} · ${tab.centerLat.toFixed(4)}, ${tab.centerLon.toFixed(4)}`,
      overlapsExisting,
      !overlapsExisting
    );

    const padBbox = getActiveViewportBbox(tab, 1.85);
    // Clamp padded bbox slightly around map bbox to avoid over-querying
    const [mw, ms, me, mn] = tab.meta.bbox;
    const w = Math.max(mw - 0.02, padBbox[0]);
    const s = Math.max(ms - 0.02, padBbox[1]);
    const e = Math.min(me + 0.02, padBbox[2]);
    const n = Math.min(mn + 0.02, padBbox[3]);

    const params = new URLSearchParams({
      file: tab.fileKey,
      bits: String(desiredBits),
      w: w.toFixed(6),
      s: s.toFixed(6),
      e: e.toFixed(6),
      n: n.toFixed(6),
      subdivs: state.options.subdivs ? "1" : "0",
    });

    try {
      const res = await fetch(`/api/map/features?${params.toString()}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);
      if (token !== tab.fetchToken) return; // Stale response

      tab.features = data;
      tab.fetchedBbox = [w, s, e, n];
      tab.fetchedBits = data.bits;
      tab.fetchedSubdivs = state.options.subdivs;
      setTabLoading(tab, null);

      if (tab.id === state.activeTabId) {
        $("status-perf").textContent = `${data.bits}b · ${data.queryMs} ms`;
        updateLayerCounts(tab);
        updateViewportStats(tab);
        renderAllCanvases();
      }
    } catch (err) {
      if (token === tab.fetchToken) setTabLoading(tab, null);
      if (tab.id === state.activeTabId) {
        setStatus(`Query error: ${err.message}`);
      }
    }
  }

  // ===== Projection & Canvas Rendering Engine =====
  function makeProjection(tab, width, height) {
    const cosLat = Math.cos((tab.centerLat * Math.PI) / 180);
    const scaleY = tab.pxPerDegLat;
    const scaleX = scaleY * cosLat;
    const cx = width / 2;
    const cy = height / 2;
    return {
      width,
      height,
      scaleX,
      scaleY,
      toX: (lon) => cx + (lon - tab.centerLon) * scaleX,
      toY: (lat) => cy - (lat - tab.centerLat) * scaleY,
      toLon: (x) => tab.centerLon + (x - cx) / scaleX,
      toLat: (y) => tab.centerLat - (y - cy) / scaleY,
    };
  }

  function renderAllCanvases() {
    const tab = getActiveTab();
    if (state.viewMode === "browser" || state.viewMode === "split") {
      renderCanvas(elBrowserCanvas, browserCtx, tab, false);
    }
    if (state.viewMode === "fenix8" || state.viewMode === "split") {
      renderCanvas(elFenixCanvas, fenixCtx, tab, true);
    }
    if (tab) {
      updateOmnibarFromTab(tab);
      updateHud(tab);
    }
  }

  function getLineScales(isFenix) {
    const mode = state.lineScaleMode;
    if (mode === "fenix2x") return { vecScale: 2.0, bmpScale: 1.0 };
    if (mode === "bmp05x") return { vecScale: 1.0, bmpScale: 0.5 };
    if (mode === "raw") return { vecScale: 1.0, bmpScale: 1.0 };
    // 'auto': Fenix 8 circular display uses true HiDPI Vector 2.0x; Web Map uses slim Bitmap 0.5x
    return isFenix ? { vecScale: 2.0, bmpScale: 1.0 } : { vecScale: 1.0, bmpScale: 0.5 };
  }

  function drawBitmapStampedPolyline(ctx, ptsX, ptsY, img, segCount, bmpScale = 1.0, flipY = true) {
    // Stamp 32xH line pattern image tangent-aligned along polyline segments.
    // On Garmin Fenix 8 hardware, UseOrientation=Y line XPMs draw row 0 on the
    // RIGHT side (+Y in screen-space rotated coords) and row H-1 on the LEFT (-Y)
    // of the polyline travel direction, so flip Y when flipY is true.
    const patW = Math.max(4, (img.width || 32) * bmpScale);
    const patH = Math.max(1, (img.height || 4) * bmpScale);
    const halfH = patH / 2;
    let carry = 0;

    for (let i = 0; i < segCount; i++) {
      const x1 = ptsX[i], y1 = ptsY[i];
      const x2 = ptsX[i + 1], y2 = ptsY[i + 1];
      const dx = x2 - x1;
      const dy = y2 - y1;
      const segLen = Math.hypot(dx, dy);
      if (segLen < 0.5) continue;

      const angle = Math.atan2(dy, dx);
      ctx.save();
      ctx.translate(x1, y1);
      ctx.rotate(angle);
      // Clip tightly to this segment length so stamps never overshoot corners
      ctx.beginPath();
      ctx.rect(0, -halfH - 0.5, segLen, patH + 1);
      ctx.clip();
      if (flipY) {
        ctx.scale(1, -1);
      }

      let pos = -carry;
      while (pos < segLen) {
        ctx.drawImage(img, pos, -halfH, patW, patH);
        pos += patW;
      }
      ctx.restore();
      carry = (carry + segLen) % patW;
    }
  }

  function renderCanvas(canvas, ctx, tab, isFenix) {
    const dpr = window.devicePixelRatio || 1;
    let cssW, cssH;
    if (isFenix) {
      cssW = 454;
      cssH = 454;
    } else {
      cssW = Math.max(100, canvas.clientWidth);
      cssH = Math.max(100, canvas.clientHeight);
    }
    const targetW = Math.round(cssW * dpr);
    const targetH = Math.round(cssH * dpr);
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }

    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const isNight = tab ? tab.theme === "night" : false;

    // Background fill (AMOLED pure black in night, TYP 0x4b or soft paper in day)
    let bgFill = isNight ? "#0B0D11" : "#ECEAE4";
    if (tab && tab.meta && tab.meta.typ.polygons["0x4b"]) {
      const bgPoly = tab.meta.typ.polygons["0x4b"];
      bgFill = isNight ? bgPoly.nightFg : bgPoly.dayFg;
    }
    ctx.fillStyle = bgFill;
    ctx.fillRect(0, 0, cssW, cssH);

    if (!tab || !tab.meta) {
      ctx.fillStyle = "#9aa0a6";
      ctx.font = "14px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(t("selectOrDrop"), cssW / 2, cssH / 2);
      ctx.restore();
      return;
    }

    const proj = makeProjection(tab, cssW, cssH);
    const typ = tab.meta.typ;
    const hlType = tab.highlightedType;
    const usePatterns = state.options.patterns;

    // Collect labels to render on top after all vector layers (Garmin draws labels above lines/polygons)
    const pendingLineLabels = [];
    const pendingPointLabels = [];

    // ===== 0. Nationwide Tile Footprint Overview (when zoomed out over > 48 tiles) =====
    if (tab.features && tab.features.overviewOnly && tab.meta.tileFootprint) {
      ctx.save();
      ctx.fillStyle = isNight ? "rgba(78, 142, 255, 0.22)" : "rgba(59, 130, 246, 0.18)";
      ctx.strokeStyle = isNight ? "rgba(138, 180, 248, 0.55)" : "rgba(37, 99, 235, 0.45)";
      ctx.lineWidth = 0.8;
      for (const box of tab.meta.tileFootprint) {
        const x1 = proj.toX(box[0]);
        const y1 = proj.toY(box[3]);
        const x2 = proj.toX(box[2]);
        const y2 = proj.toY(box[1]);
        if (x2 < -2 || x1 > cssW + 2 || y2 < -2 || y1 > cssH + 2) continue;
        const rw = Math.max(1, x2 - x1);
        const rh = Math.max(1, y2 - y1);
        ctx.fillRect(x1, y1, rw, rh);
        if (rw >= 4 && rh >= 4) ctx.strokeRect(x1, y1, rw, rh);
      }
      // Subtle centered banner
      const msg = t("overviewBanner", { tiles: (tab.features.matchingTiles || 0).toLocaleString() });
      ctx.font = '600 12px "Yu Gothic UI", "Meiryo", system-ui, sans-serif';
      const tw = ctx.measureText(msg).width + 24;
      const bx = (cssW - tw) / 2;
      const by = isFenix ? 68 : 56;
      ctx.fillStyle = "rgba(20, 22, 28, 0.86)";
      ctx.beginPath();
      ctx.roundRect(bx, by, tw, 28, 14);
      ctx.fill();
      ctx.strokeStyle = "rgba(138, 180, 248, 0.5)";
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.fillStyle = "#e8eaed";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(msg, cssW / 2, by + 14);
      ctx.restore();
    }

    if (tab.features && tab.features.layers) {
      const visibleLayers = tab.features.layers.filter((ly) => tab.layerVisible.get(ly.priority));

      // ===== PASS 1: ALL POLYGONS (across draw_priority layers, sorted by TYP Section 7 drawOrder) =====
      for (const ly of visibleLayers) {
        for (const pg of ly.polygons) {
          const c = pg.c;
          if (c.length < 6) continue;
          // Quick screen-space bbox reject
          let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
          for (let i = 0; i < c.length; i += 2) {
            const x = proj.toX(c[i]);
            const y = proj.toY(c[i + 1]);
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }
          if (maxX < -2 || minX > cssW + 2 || maxY < -2 || minY > cssH + 2) continue;

          const st = typ.polygons[pg.t];
          ctx.beginPath();
          ctx.moveTo(proj.toX(c[0]), proj.toY(c[1]));
          for (let i = 2; i < c.length; i += 2) {
            ctx.lineTo(proj.toX(c[i]), proj.toY(c[i + 1]));
          }
          ctx.closePath();

          if (st) {
            if (usePatterns && st.hasBitmap) {
              const patImg = isNight
                ? tab.assets.polyPatternsNight.get(pg.t)
                : tab.assets.polyPatternsDay.get(pg.t);
              if (patImg) {
                const pat = ctx.createPattern(patImg, "repeat");
                ctx.fillStyle = pat || (isNight ? st.nightFg : st.dayFg);
              } else {
                ctx.fillStyle = isNight ? st.nightFg : st.dayFg;
              }
            } else {
              ctx.fillStyle = isNight ? st.nightFg : st.dayFg;
            }
          } else {
            ctx.fillStyle = isNight ? "#26303d" : "#d8e0d8";
          }
          ctx.fill();

          if (hlType && pg.t === hlType) {
            ctx.strokeStyle = "#ff2e63";
            ctx.lineWidth = 2.5;
            ctx.stroke();
          }
        }
      }

      // ===== PASS 2: ALL POLYLINES (across draw_priority layers, 2-pass casing within each layer) =====
      const { vecScale, bmpScale } = getLineScales(isFenix);
      for (const ly of visibleLayers) {
        ctx.lineCap = "round";
        ctx.lineJoin = "round";

        // Separate cased roads/bridges so all casings in this layer render before inner fills
        // (eliminates border cut-through at same-layer road intersections; bridges keep butt caps)
        const casedRoads = [];

        for (const pl of ly.polylines) {
          const c = pl.c;
          if (c.length < 4) continue;
          const nPts = c.length >> 1;
          const xs = new Float64Array(nPts);
          const ys = new Float64Array(nPts);
          let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
          for (let i = 0; i < nPts; i++) {
            const x = proj.toX(c[i * 2]);
            const y = proj.toY(c[i * 2 + 1]);
            xs[i] = x;
            ys[i] = y;
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }
          if (maxX < -16 || minX > cssW + 16 || maxY < -16 || minY > cssH + 16) continue;

          const st = typ.lines[pl.t];
          const isHl = hlType && pl.t === hlType;
          const fg = isHl ? "#ff2e63" : (st ? (isNight ? st.nightFg : st.dayFg) : (isNight ? "#8a98a8" : "#555555"));
          const bg = st ? (isNight ? st.nightBg : st.dayBg) : null;

          const buildPath = () => {
            ctx.beginPath();
            ctx.moveTo(xs[0], ys[0]);
            for (let i = 1; i < nPts; i++) ctx.lineTo(xs[i], ys[i]);
          };

          if (!st || st.arrayLines === 0 || !usePatterns) {
            const rawLw = st ? st.lineWidth : 1;
            const rawTw = st && st.totalWidth ? st.totalWidth : rawLw;
            const lw = Math.max(0.8, rawLw * vecScale + (isHl ? 2 : 0));
            const tw = Math.max(lw, rawTw * vecScale + (isHl ? 2 : 0));
            if (tw > lw && bg) {
              // Defer cased vector roads to 2-pass rendering (all casings -> all fills)
              casedRoads.push({ xs, ys, nPts, lw, tw, fg, bg, cap: "round" });
            } else {
              ctx.setLineDash([]);
              ctx.lineCap = "round";
              buildPath();
              ctx.strokeStyle = fg;
              ctx.lineWidth = lw;
              ctx.stroke();
            }
          } else {
            const pInfo = st.patternInfo || { kind: "solid" };
            const h = Math.max(1, st.arrayLines);
            const scaledH = Math.max(0.85, h * bmpScale);

            if (pInfo.kind === "solid") {
              ctx.setLineDash([]);
              ctx.lineCap = "butt";
              buildPath();
              ctx.strokeStyle = fg;
              ctx.lineWidth = scaledH + (isHl ? 2 : 0);
              ctx.stroke();
            } else if (pInfo.kind === "dash") {
              const dashScaled = pInfo.dash.map((d) => Math.max(1, d * bmpScale));
              if (bg) {
                ctx.setLineDash([]);
                ctx.lineCap = "butt";
                buildPath();
                ctx.strokeStyle = bg;
                ctx.lineWidth = scaledH;
                ctx.stroke();
              }
              ctx.setLineDash(dashScaled);
              ctx.lineDashOffset = (pInfo.dashOffset || 0) * bmpScale;
              ctx.lineCap = "butt";
              buildPath();
              ctx.strokeStyle = fg;
              ctx.lineWidth = scaledH + (isHl ? 2 : 0);
              ctx.stroke();
              ctx.setLineDash([]);
              ctx.lineCap = "round";
            } else if (pInfo.kind === "stripes") {
              // Symmetric cased bitmap line (solid_open bridges/viaducts):
              // Supports BOTH [0..0, 1..1, 0..0] (bg border + fg fill) and [1..1, 0..0, 1..1] (fg border + bg fill)
              // Uses lineCap = "butt" so bridge ends remain cleanly open without dark end-cap bars.
              const rows = pInfo.rows;
              const firstOne = rows.indexOf(1);
              const lastOne = rows.lastIndexOf(1);
              const firstZero = rows.indexOf(0);
              const lastZero = rows.lastIndexOf(0);
              const isBgBorder = rows[0] === 0 && rows[h - 1] === 0 && firstOne > 0 && lastOne < h - 1;
              const isFgBorder = rows[0] === 1 && rows[h - 1] === 1 && firstZero > 0 && lastZero < h - 1;

              if (isBgBorder && bg) {
                const innerPx = (lastOne - firstOne + 1) * bmpScale;
                casedRoads.push({
                  xs,
                  ys,
                  nPts,
                  lw: Math.max(0.8, innerPx + (isHl ? 2 : 0)),
                  tw: Math.max(1.2, scaledH + (isHl ? 2 : 0)),
                  fg,
                  bg,
                  cap: "butt",
                });
              } else if (isFgBorder && bg) {
                const innerPx = (lastZero - firstZero + 1) * bmpScale;
                casedRoads.push({
                  xs,
                  ys,
                  nPts,
                  lw: Math.max(0.8, innerPx + (isHl ? 2 : 0)),
                  tw: Math.max(1.2, scaledH + (isHl ? 2 : 0)),
                  fg: bg,
                  bg: fg,
                  cap: "butt",
                });
              } else {
                const lImg = isNight ? tab.assets.lineImgsNight.get(pl.t) : tab.assets.lineImgsDay.get(pl.t);
                if (lImg) {
                  drawBitmapStampedPolyline(ctx, xs, ys, lImg, nPts - 1, bmpScale, st.useOrientation !== false);
                } else {
                  ctx.setLineDash([]);
                  ctx.lineCap = "butt";
                  buildPath();
                  ctx.strokeStyle = fg;
                  ctx.lineWidth = scaledH;
                  ctx.stroke();
                }
              }
            } else if (pInfo.kind === "bitmap") {
              const lImg = isNight ? tab.assets.lineImgsNight.get(pl.t) : tab.assets.lineImgsDay.get(pl.t);
              if (lImg && maxX - minX + maxY - minY > 4) {
                drawBitmapStampedPolyline(ctx, xs, ys, lImg, nPts - 1, bmpScale, st.useOrientation !== false);
              } else {
                ctx.setLineDash([]);
                ctx.lineCap = "butt";
                buildPath();
                ctx.strokeStyle = fg;
                ctx.lineWidth = Math.max(1, scaledH * 0.7);
                ctx.stroke();
              }
              if (isHl) {
                ctx.setLineDash([]);
                buildPath();
                ctx.strokeStyle = "#ff2e63";
                ctx.lineWidth = 2;
                ctx.stroke();
              }
            }
          }

          // Collect line label (e.g., contour elevation / road name)
          if (state.options.labels && pl.l && nPts >= 2) {
            const fontStyle = st && st.font ? st.font.style : "Default";
            if (fontStyle !== "NoLabel" || state.options.showNoLabel) {
              const mid = nPts >> 1;
              const mx = xs[mid];
              const my = ys[mid];
              if (mx >= 16 && mx <= cssW - 16 && my >= 16 && my <= cssH - 16) {
                const isContour = CONTOUR_TYPES.has(pl.t);
                const text = isContour ? formatContourLabel(pl.l) : pl.l;
                const pA = Math.max(0, mid - 1);
                const pB = Math.min(nPts - 1, mid + 1);
                let ang = Math.atan2(ys[pB] - ys[pA], xs[pB] - xs[pA]);
                if (ang > Math.PI / 2 || ang < -Math.PI / 2) ang += Math.PI;
                pendingLineLabels.push({
                  text,
                  x: mx,
                  y: my,
                  angle: ang,
                  color: (st && st.font && (isNight ? st.font.nightColor : st.font.dayColor)) || fg,
                  size: isContour ? 9.5 : 11,
                });
              }
            }
          }
        }

        // Execute 2-pass rendering for cased roads/bridges in this layer (narrower first -> wider on top)
        if (casedRoads.length) {
          casedRoads.sort((a, b) => a.lw - b.lw);
          ctx.setLineDash([]);
          ctx.lineJoin = "round";
          // Pass 1: All outer casings
          for (const rd of casedRoads) {
            ctx.lineCap = rd.cap || "round";
            ctx.beginPath();
            ctx.moveTo(rd.xs[0], rd.ys[0]);
            for (let i = 1; i < rd.nPts; i++) ctx.lineTo(rd.xs[i], rd.ys[i]);
            ctx.strokeStyle = rd.bg;
            ctx.lineWidth = rd.tw;
            ctx.stroke();
          }
          // Pass 2: All inner fills
          for (const rd of casedRoads) {
            ctx.lineCap = rd.cap || "round";
            ctx.beginPath();
            ctx.moveTo(rd.xs[0], rd.ys[0]);
            for (let i = 1; i < rd.nPts; i++) ctx.lineTo(rd.xs[i], rd.ys[i]);
            ctx.strokeStyle = rd.fg;
            ctx.lineWidth = rd.lw;
            ctx.stroke();
          }
          ctx.lineCap = "round";
        }
      }

      // ===== PASS 3: ALL POINTS / POI ICONS (Garmin draws POIs above ALL polylines across layers) =====
      for (const ly of visibleLayers) {
        for (const pt of ly.points) {
          const x = proj.toX(pt.lon);
          const y = proj.toY(pt.lat);
          if (x < -24 || x > cssW + 24 || y < -24 || y > cssH + 24) continue;

          const st = typ.points[pt.t];
          const isHl = hlType && pt.t === hlType;
          let iconH = 8;

          if (state.options.icons) {
            const img = st
              ? (isNight ? tab.assets.pointImgsNight.get(pt.t) : tab.assets.pointImgsDay.get(pt.t))
              : null;
            if (img) {
              const iw = st.width || img.width;
              const ih = st.height || img.height;
              iconH = ih;
              ctx.drawImage(img, Math.round(x - iw / 2), Math.round(y - ih / 2), iw, ih);
            } else {
              ctx.fillStyle = isNight ? "#8ab4f8" : "#333333";
              ctx.beginPath();
              ctx.arc(x, y, 2.5, 0, Math.PI * 2);
              ctx.fill();
            }
          }

          if (isHl) {
            ctx.strokeStyle = "#ff2e63";
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.arc(x, y, 12, 0, Math.PI * 2);
            ctx.stroke();
          }

          if (state.options.labels && pt.l) {
            const fontStyle = st && st.font ? st.font.style : "Default";
            if (fontStyle !== "NoLabel" || state.options.showNoLabel) {
              const sizeMap = { Small: 10.5, Normal: 12, Large: 14, Default: 11.5 };
              const fSize = sizeMap[fontStyle] || 11.5;
              const fColor =
                (st && st.font && (isNight ? st.font.nightColor : st.font.dayColor)) ||
                (isNight ? "#f1f3f4" : "#1a1c1e");
              pendingPointLabels.push({
                text: pt.l,
                x,
                y: y + (iconH > 4 ? iconH / 2 + 8 : 6),
                size: fSize,
                color: fColor,
                priority: fontStyle === "Large" ? 3 : fontStyle === "Normal" ? 2 : 1,
              });
            }
          }
        }
      }
    }

    // ===== 4. TRE Subdivision Debug Grid =====
    if (state.options.subdivs && tab.features && tab.features.subdivs) {
      ctx.save();
      ctx.setLineDash([4, 3]);
      ctx.lineWidth = 1;
      for (const sd of tab.features.subdivs) {
        const [sw, ss, se, sn, prio] = sd;
        if (!tab.layerVisible.get(prio)) continue;
        const x1 = proj.toX(sw), y1 = proj.toY(sn);
        const x2 = proj.toX(se), y2 = proj.toY(ss);
        ctx.strokeStyle = prio % 2 === 0 ? "rgba(255,152,0,0.6)" : "rgba(0,229,255,0.55)";
        ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      }
      ctx.restore();
    }

    // ===== 5. Label Rendering with Collision Avoidance =====
    if (state.options.labels) {
      const placed = [];
      const collides = (x1, y1, x2, y2) => {
        for (let i = 0; i < placed.length; i++) {
          const b = placed[i];
          if (!(x2 < b[0] || x1 > b[2] || y2 < b[1] || y1 > b[3])) return true;
        }
        return false;
      };

      const haloColor = isNight ? "rgba(0, 0, 0, 0.88)" : "rgba(255, 255, 255, 0.88)";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";

      // Sort point labels so Large/Normal place names win over minor points
      pendingPointLabels.sort((a, b) => b.priority - a.priority);
      const placedTexts = [];
      const isDuplicateNearby = (text, x, y, radius = 58) => {
        for (let i = 0; i < placedTexts.length; i++) {
          const pt = placedTexts[i];
          if (pt.text === text && Math.hypot(pt.x - x, pt.y - y) < radius) return true;
        }
        return false;
      };

      for (const lb of pendingPointLabels) {
        if (isDuplicateNearby(lb.text, lb.x, lb.y, 64)) continue;
        ctx.font = `600 ${lb.size}px "Yu Gothic UI", "Meiryo", system-ui, sans-serif`;
        const w = ctx.measureText(lb.text).width + 6;
        const h = lb.size + 4;
        const bx1 = lb.x - w / 2, by1 = lb.y - h / 2;
        const bx2 = lb.x + w / 2, by2 = lb.y + h / 2;
        if (bx1 < 4 || bx2 > cssW - 4 || by1 < 4 || by2 > cssH - 4) continue;
        if (collides(bx1, by1, bx2, by2)) continue;
        placed.push([bx1, by1, bx2, by2]);
        placedTexts.push({ text: lb.text, x: lb.x, y: lb.y });

        ctx.lineWidth = 3;
        ctx.strokeStyle = haloColor;
        ctx.strokeText(lb.text, lb.x, lb.y);
        ctx.fillStyle = lb.color;
        ctx.fillText(lb.text, lb.x, lb.y);
      }

      for (const lb of pendingLineLabels) {
        ctx.font = `500 ${lb.size}px "Segoe UI", system-ui, sans-serif`;
        const w = ctx.measureText(lb.text).width + 10;
        const h = lb.size + 6;
        const bx1 = lb.x - w / 2, by1 = lb.y - h / 2;
        const bx2 = lb.x + w / 2, by2 = lb.y + h / 2;
        if (collides(bx1, by1, bx2, by2)) continue;
        placed.push([bx1, by1, bx2, by2]);

        ctx.save();
        ctx.translate(lb.x, lb.y);
        ctx.rotate(lb.angle);
        ctx.lineWidth = 2.6;
        ctx.strokeStyle = haloColor;
        ctx.strokeText(lb.text, 0, 0);
        ctx.fillStyle = lb.color;
        ctx.fillText(lb.text, 0, 0);
        ctx.restore();
      }
    }

    // ===== 6. Optional 454x454 Circular Fenix 8 Frame Guide in Browser Mode =====
    if (!isFenix && state.options.watchRing) {
      ctx.save();
      ctx.strokeStyle = isNight ? "rgba(138, 180, 248, 0.75)" : "rgba(26, 115, 232, 0.75)";
      ctx.lineWidth = 1.8;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.arc(cssW / 2, cssH / 2, 227, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.font = "600 11px Consolas, monospace";
      ctx.fillStyle = isNight ? "#8ab4f8" : "#1a73e8";
      ctx.textAlign = "center";
      ctx.fillText("Fenix 8 454×454 AMOLED Frame", cssW / 2, cssH / 2 - 234);
      ctx.restore();
    }

    // ===== 7. Inspect Marker =====
    if (tab.lastInspect) {
      const ix = proj.toX(tab.lastInspect.lon);
      const iy = proj.toY(tab.lastInspect.lat);
      ctx.save();
      ctx.strokeStyle = "#ff453a";
      ctx.fillStyle = "rgba(255, 69, 58, 0.25)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(ix, iy, 8, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    }

    ctx.restore();
  }

  // ===== Click-to-Inspect Hit Testing =====
  function distPointToSeg(px, py, x1, y1, x2, y2) {
    const dx = x2 - x1, dy = y2 - y1;
    const l2 = dx * dx + dy * dy;
    if (l2 === 0) return Math.hypot(px - x1, py - y1);
    const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / l2));
    return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
  }

  function pointInPolygon(px, py, coords, proj) {
    let inside = false;
    const n = coords.length >> 1;
    for (let i = 0, j = n - 1; i < n; j = i++) {
      const xi = proj.toX(coords[i * 2]), yi = proj.toY(coords[i * 2 + 1]);
      const xj = proj.toX(coords[j * 2]), yj = proj.toY(coords[j * 2 + 1]);
      const intersect = ((yi > py) !== (yj > py)) && (px < ((xj - xi) * (py - yi)) / (yj - yi + 1e-12) + xi);
      if (intersect) inside = !inside;
    }
    return inside;
  }

  function inspectAtScreen(canvas, clientX, clientY, isFenix) {
    const tab = getActiveTab();
    if (!tab || !tab.meta || !tab.features) return;
    const rect = canvas.getBoundingClientRect();
    const scaleFactor = isFenix ? 454 / rect.width : 1;
    const x = (clientX - rect.left) * scaleFactor;
    const y = (clientY - rect.top) * scaleFactor;
    const w = isFenix ? 454 : rect.width;
    const h = isFenix ? 454 : rect.height;
    const proj = makeProjection(tab, w, h);
    const lon = proj.toLon(x);
    const lat = proj.toLat(y);

    const hits = [];
    const typ = tab.meta.typ;

    // Search top-most layer first
    const layersRev = [...tab.features.layers].reverse();
    for (const ly of layersRev) {
      if (!tab.layerVisible.get(ly.priority)) continue;

      // Points within 14px
      for (const pt of ly.points) {
        const d = Math.hypot(proj.toX(pt.lon) - x, proj.toY(pt.lat) - y);
        if (d <= 14) {
          hits.push({
            kind: "point",
            dist: d,
            priority: ly.priority,
            layerLabel: ly.label,
            type: pt.t,
            label: pt.l || "",
            typInfo: typ.points[pt.t] || null,
            lon: pt.lon,
            lat: pt.lat,
          });
        }
      }

      // Polylines within 8px
      for (const pl of ly.polylines) {
        const c = pl.c;
        let bestD = Infinity;
        for (let i = 0; i < c.length - 2; i += 2) {
          const d = distPointToSeg(x, y, proj.toX(c[i]), proj.toY(c[i + 1]), proj.toX(c[i + 2]), proj.toY(c[i + 3]));
          if (d < bestD) bestD = d;
        }
        if (bestD <= 8) {
          hits.push({
            kind: "polyline",
            dist: bestD + 20,
            priority: ly.priority,
            layerLabel: ly.label,
            type: pl.t,
            label: pl.l || "",
            typInfo: typ.lines[pl.t] || null,
            vertices: c.length >> 1,
          });
        }
      }

      // Polygons containing click point
      for (let i = ly.polygons.length - 1; i >= 0; i--) {
        const pg = ly.polygons[i];
        if (pg.c.length >= 6 && pointInPolygon(x, y, pg.c, proj)) {
          hits.push({
            kind: "polygon",
            dist: 100,
            priority: ly.priority,
            layerLabel: ly.label,
            type: pg.t,
            label: pg.l || "",
            typInfo: typ.polygons[pg.t] || null,
            vertices: pg.c.length >> 1,
          });
        }
      }
    }

    hits.sort((a, b) => a.dist - b.dist);
    tab.lastInspect = { lon, lat, hits: hits.slice(0, 15) };
    renderInspectPanel(tab);
    renderAllCanvases();
  }

  // ===== Canvas Interaction (Pan / Zoom / Click) =====
  function attachCanvasControls(canvas, isFenix) {
    let dragging = false;
    let moved = false;
    let lastX = 0;
    let lastY = 0;
    let downX = 0;
    let downY = 0;

    canvas.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      dragging = true;
      moved = false;
      lastX = downX = e.clientX;
      lastY = downY = e.clientY;
      canvas.setPointerCapture(e.pointerId);
    });

    canvas.addEventListener("pointermove", (e) => {
      const tab = getActiveTab();
      if (!tab) return;

      const rect = canvas.getBoundingClientRect();
      const sf = isFenix ? 454 / rect.width : 1;

      if (dragging) {
        const dx = (e.clientX - lastX) * sf;
        const dy = (e.clientY - lastY) * sf;
        if (Math.hypot(e.clientX - downX, e.clientY - downY) > 3) moved = true;
        lastX = e.clientX;
        lastY = e.clientY;

        const cosLat = Math.cos((tab.centerLat * Math.PI) / 180);
        tab.centerLon -= dx / (tab.pxPerDegLat * cosLat);
        tab.centerLat += dy / tab.pxPerDegLat;
        renderAllCanvases();
        scheduleFeatureFetch(tab, 110);
      } else if (!isFenix) {
        const proj = makeProjection(tab, rect.width, rect.height);
        const lon = proj.toLon(e.clientX - rect.left);
        const lat = proj.toLat(e.clientY - rect.top);
        $("browser-coords").textContent = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
      }
    });

    canvas.addEventListener("pointerup", (e) => {
      if (!dragging) return;
      dragging = false;
      try { canvas.releasePointerCapture(e.pointerId); } catch (_) {}
      const tab = getActiveTab();
      if (!tab) return;
      if (moved) {
        pushHistory(tab);
        scheduleFeatureFetch(tab, 30);
      } else {
        inspectAtScreen(canvas, e.clientX, e.clientY, isFenix);
        switchDrawerTab("inspect");
      }
    });

    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      const tab = getActiveTab();
      if (!tab) return;

      const rect = canvas.getBoundingClientRect();
      const sf = isFenix ? 454 / rect.width : 1;
      const w = isFenix ? 454 : rect.width;
      const h = isFenix ? 454 : rect.height;
      const mx = (e.clientX - rect.left) * sf;
      const my = (e.clientY - rect.top) * sf;

      const before = makeProjection(tab, w, h);
      const anchorLon = before.toLon(mx);
      const anchorLat = before.toLat(my);

      const factor = e.deltaY < 0 ? 1.28 : 1 / 1.28;
      tab.pxPerDegLat = Math.max(15, Math.min(2500000, tab.pxPerDegLat * factor));

      // Keep cursor anchor point fixed
      const cosLat = Math.cos((tab.centerLat * Math.PI) / 180);
      tab.centerLon = anchorLon - (mx - w / 2) / (tab.pxPerDegLat * cosLat);
      tab.centerLat = anchorLat + (my - h / 2) / tab.pxPerDegLat;

      renderAllCanvases();
      scheduleFeatureFetch(tab, 110);
    }, { passive: false });

    canvas.addEventListener("dblclick", (e) => {
      const tab = getActiveTab();
      if (!tab) return;
      zoomByFactor(tab, 1.8);
    });
  }

  function zoomByFactor(tab, factor) {
    if (!tab) return;
    tab.pxPerDegLat = Math.max(15, Math.min(2500000, tab.pxPerDegLat * factor));
    pushHistory(tab);
    renderAllCanvases();
    scheduleFeatureFetch(tab, 50);
  }

  // ===== UI Rendering & Synchronization =====
  function setStatus(msg) {
    $("status-left").textContent = msg;
  }

  function renderTabs() {
    elTabs.innerHTML = "";
    for (const tab of state.tabs) {
      const el = document.createElement("div");
      el.className = `browser-tab ${tab.id === state.activeTabId ? "active" : ""}`;
      el.title = tab.meta ? tab.meta.path : tab.fileName;
      el.innerHTML = `
        <span class="tab-icon">${tab.theme === "night" ? "🌙" : "🗺"}</span>
        <span class="tab-title">${tab.fileName}</span>
        <button class="tab-close" title="${t("tabClose")}">×</button>
      `;
      el.addEventListener("click", (e) => {
        if (e.target.classList.contains("tab-close")) {
          closeTab(tab.id);
          return;
        }
        activateTab(tab);
      });
      elTabs.appendChild(el);
    }
  }

  function renderBookmarks() {
    elBookmarks.innerHTML = "";
    const wmSel = $("webmap-file-select");
    if (wmSel) wmSel.innerHTML = "";
    const active = getActiveTab();
    for (const f of state.files) {
      const btn = document.createElement("button");
      const isCur = active && active.fileKey === f.key;
      btn.className = `bm-pill ${isCur ? "active" : ""}`;
      btn.title = t("bookmarkTitle", { path: f.path, size: fmtBytes(f.size) });
      btn.innerHTML = `<span>${f.name}</span><span class="bm-size">${fmtBytes(f.size)}</span>`;
      btn.addEventListener("click", (e) => {
        openOrSwitchToFile(f, e.ctrlKey);
      });
      btn.addEventListener("auxclick", (e) => {
        if (e.button === 1) createTab(f);
      });
      elBookmarks.appendChild(btn);

      if (wmSel) {
        const opt = document.createElement("option");
        opt.value = f.key;
        opt.textContent = `${f.name} (${fmtBytes(f.size)})`;
        if (isCur) opt.selected = true;
        wmSel.appendChild(opt);
      }
    }
  }

  function openOrSwitchToFile(f, forceNewTab = false) {
    const existing = state.tabs.find((t) => t.fileKey === f.key);
    if (existing && !forceNewTab) {
      activateTab(existing);
    } else {
      createTab(f);
    }
  }

  function updateNavButtons() {
    const tab = getActiveTab();
    $("btn-back").disabled = !tab || tab.historyIdx <= 0;
    $("btn-forward").disabled = !tab || tab.historyIdx >= tab.history.length - 1;
  }

  function updateOmnibarFromTab(tab) {
    if (document.activeElement === elOmnibar) return;
    const bits = tab.fetchedBits || tab.lockedBits || 24;
    elOmnibar.value = `garmin://${tab.fileName}/@${tab.centerLat.toFixed(5)},${tab.centerLon.toFixed(5)},${bits}b`;
  }

  function updateHud(tab) {
    const bits = tab.fetchedBits || tab.lockedBits || 24;
    const sbBrowser = computeScaleBar(tab.pxPerDegLat, 100);
    $("browser-scale-bar").style.width = `${sbBrowser.widthPx}px`;
    $("browser-scale-text").textContent = sbBrowser.text;
    $("browser-coords").textContent = `${tab.centerLat.toFixed(5)}, ${tab.centerLon.toFixed(5)}`;
    $("browser-level-badge").textContent = `bits ${bits}${tab.lockedBits ? " (lock)" : ""}`;

    const sbFenix = computeScaleBar(tab.pxPerDegLat, 68);
    $("fenix-scale-bar").style.width = `${sbFenix.widthPx}px`;
    $("fenix-scale-text").textContent = sbFenix.text;
    $("fenix-zoom-pill").textContent = `${bits}b · ${tab.theme === "night" ? "Night" : "Day"}`;
    elFenixHud.classList.toggle("hidden", !state.options.hud);

    // Status bar
    const c = tab.features ? tab.features.counts : { polygons: 0, polylines: 0, points: 0 };
    setStatus(
      `${tab.fileName}  |  ${tab.meta ? tab.meta.layers.length : 0} layers  |  ` +
      `Poly ${c.polygons.toLocaleString()} · Line ${c.polylines.toLocaleString()} · Pt ${c.points.toLocaleString()}`
    );
  }

  function syncUIForActiveTab() {
    const tab = getActiveTab();
    updateNavButtons();

    // Theme button
    const isNight = tab ? tab.theme === "night" : false;
    $("theme-icon").textContent = isNight ? "🌙" : "☀";
    $("theme-label").textContent = isNight ? "Night" : "Day";
    $("btn-theme").classList.toggle("night-active", isNight);
    const fcTheme = $("fc-theme-btn");
    if (fcTheme) fcTheme.textContent = isNight ? "🌙" : "☀";
    const wmSel = $("webmap-file-select");
    if (wmSel && tab) wmSel.value = tab.fileKey;

    if (!tab || !tab.meta) {
      updateLoadingUI(tab);
      $("layers-list").innerHTML = `<div class="muted-note">${t("noMapLoaded")}</div>`;
      $("bits-selector").innerHTML = "";
      $("typ-list").innerHTML = "";
      $("img-meta-kv").innerHTML = "";
      $("subfiles-list").innerHTML = "";
      return;
    }

    if (tab.features) {
      $("status-perf").textContent = `${tab.features.bits}b · ${tab.features.queryMs} ms`;
    } else if (tab.meta.loadMs != null) {
      $("status-perf").textContent = `Meta ${tab.meta.loadMs} ms`;
    }
    renderLayersPanel(tab);
    renderBitsSelector(tab);
    renderTypPanel(tab);
    renderImgInfoPanel(tab);
    renderInspectPanel(tab);
    updateViewportStats(tab);
    updateOmnibarFromTab(tab);
    updateLoadingUI(tab);
  }

  function renderLayersPanel(tab) {
    const box = $("layers-list");
    const pop = $("wm-layers-popover");
    box.innerHTML = "";
    if (pop) pop.innerHTML = "";
    // Show highest draw priority on top (like GIS / Photoshop layer stack)
    const layers = [...tab.meta.layers].reverse();
    for (const ly of layers) {
      const card = document.createElement("div");
      card.className = "layer-card";
      const checked = tab.layerVisible.get(ly.priority) !== false;
      card.innerHTML = `
        <input type="checkbox" ${checked ? "checked" : ""} data-prio="${ly.priority}" />
        <div class="layer-info">
          <div class="layer-title-row">
            <span class="layer-name">${ly.label}</span>
            <span class="layer-badge ${ly.transparent ? "badge-trans" : "badge-opaque"}">
              ${ly.transparent ? "Transparent" : "Opaque"}
            </span>
          </div>
          <div class="layer-counts" id="ly-cnt-${ly.priority}">
            ${ly.tileCount} tile(s) · loading...
          </div>
        </div>
      `;
      card.querySelector("input").addEventListener("change", (e) => {
        tab.layerVisible.set(ly.priority, e.target.checked);
        renderLayersPanel(tab);
        renderAllCanvases();
      });
      box.appendChild(card);

      if (pop) {
        const row = document.createElement("label");
        row.className = "wm-pop-row";
        row.innerHTML = `<input type="checkbox" ${checked ? "checked" : ""} /> <span>${ly.label}</span>`;
        row.querySelector("input").addEventListener("change", (e) => {
          tab.layerVisible.set(ly.priority, e.target.checked);
          renderLayersPanel(tab);
          renderAllCanvases();
        });
        pop.appendChild(row);
      }
    }
    updateLayerCounts(tab);
  }

  function updateLayerCounts(tab) {
    if (!tab.features) return;
    for (const ly of tab.features.layers) {
      const el = $(`ly-cnt-${ly.priority}`);
      if (el) {
        el.textContent = `Poly ${ly.polygons.length} · Line ${ly.polylines.length} · Pt ${ly.points.length}`;
      }
    }
  }

  function renderBitsSelector(tab) {
    const box = $("bits-selector");
    box.innerHTML = "";
    const addBtn = (label, val) => {
      const btn = document.createElement("button");
      btn.className = `mini-btn ${tab.lockedBits === val ? "active" : ""}`;
      btn.textContent = label;
      btn.addEventListener("click", () => {
        tab.lockedBits = val;
        renderBitsSelector(tab);
        fetchFeaturesForTab(tab, true);
      });
      box.appendChild(btn);
    };
    addBtn("Auto", null);
    for (const b of tab.meta.availableBits) {
      addBtn(`${b}b`, b);
    }
  }

  function updateViewportStats(tab) {
    const box = $("viewport-stats");
    if (!tab || !tab.features) {
      box.innerHTML = "";
      return;
    }
    const c = tab.features.counts;
    const mPerPx = (111320 / tab.pxPerDegLat).toFixed(2);
    box.innerHTML = `
      <span class="kv-k">TRE Bits</span><span class="kv-v">${tab.features.bits} bit</span>
      <span class="kv-k">Scale</span><span class="kv-v">${mPerPx} m/px</span>
      <span class="kv-k">Polygons</span><span class="kv-v">${c.polygons.toLocaleString()}</span>
      <span class="kv-k">Polylines</span><span class="kv-v">${c.polylines.toLocaleString()}</span>
      <span class="kv-k">Points</span><span class="kv-v">${c.points.toLocaleString()}</span>
      <span class="kv-k">Query</span><span class="kv-v">${tab.features.queryMs} ms</span>
    `;
  }

  function renderInspectPanel(tab) {
    const empty = $("inspect-empty");
    const box = $("inspect-results");
    if (!tab || !tab.lastInspect) {
      empty.classList.remove("hidden");
      box.innerHTML = "";
      return;
    }
    empty.classList.add("hidden");
    const { lon, lat, hits } = tab.lastInspect;
    let html = `<div class="muted-note" style="margin-bottom:8px;font-family:var(--font-mono)">${t("inspectCount", { lat: lat.toFixed(6), lon: lon.toFixed(6), count: hits.length })}</div>`;
    if (!hits.length) {
      html += `<div class="muted-note">${t("inspectNoHits")}</div>`;
    }
    for (const h of hits) {
      const typName = h.typInfo ? h.typInfo.label : t("typUndefined");
      const extra = h.kind === "polygon" && h.typInfo
        ? `DrawOrder ${h.typInfo.drawOrder} · ${h.vertices} verts`
        : h.kind === "polyline" && h.typInfo
          ? `W:${h.typInfo.lineWidth}px (${h.typInfo.patternInfo?.kind || "solid"}) · ${h.vertices} verts`
          : h.kind === "point" && h.typInfo
            ? `Icon ${h.typInfo.width}×${h.typInfo.height}px`
            : "";
      html += `
        <div class="inspect-card">
          <div class="inspect-head">
            <span class="inspect-kind kind-${h.kind}">${h.kind}</span>
            <span class="typ-code">${h.type} · ${h.layerLabel}</span>
          </div>
          <div class="inspect-title">${h.label || typName || h.type}</div>
          <div class="typ-code">TYP: ${typName}</div>
          ${extra ? `<div class="typ-code">${extra}</div>` : ""}
        </div>
      `;
    }
    box.innerHTML = html;
  }

  function renderTypPanel(tab) {
    const box = $("typ-list");
    box.innerHTML = "";
    if (!tab || !tab.meta) return;
    const typ = tab.meta.typ;
    const isNight = tab.theme === "night";
    const q = state.typSearch.trim().toLowerCase();
    const kindFilter = state.typFilterKind;

    $("btn-typ-clear-hl").classList.toggle("hidden", !tab.highlightedType);

    const items = [];
    if (kindFilter === "all" || kindFilter === "polygons") {
      for (const [k, v] of Object.entries(typ.polygons || {})) {
        items.push({ kind: "polygon", key: k, data: v });
      }
    }
    if (kindFilter === "all" || kindFilter === "lines") {
      for (const [k, v] of Object.entries(typ.lines || {})) {
        items.push({ kind: "line", key: k, data: v });
      }
    }
    if (kindFilter === "all" || kindFilter === "points") {
      for (const [k, v] of Object.entries(typ.points || {})) {
        items.push({ kind: "point", key: k, data: v });
      }
    }

    for (const item of items) {
      const lbl = item.data.label || "";
      if (q && !item.key.toLowerCase().includes(q) && !lbl.toLowerCase().includes(q)) continue;

      const row = document.createElement("div");
      row.className = `typ-row ${tab.highlightedType === item.key ? "highlighted" : ""}`;

      let swatchHtml = "";
      if (item.kind === "polygon") {
        const pat = isNight ? item.data.nightPattern : item.data.dayPattern;
        const col = isNight ? item.data.nightFg : item.data.dayFg;
        swatchHtml = pat
          ? `<img src="${pat}" alt="" />`
          : `<div style="width:100%;height:100%;background:${col}"></div>`;
      } else if (item.kind === "line") {
        const pat = isNight ? item.data.nightPattern : item.data.dayPattern;
        const col = isNight ? item.data.nightFg : item.data.dayFg;
        swatchHtml = pat
          ? `<img src="${pat}" alt="" />`
          : `<div style="width:85%;height:${Math.min(10, Math.max(2, item.data.lineWidth))}px;background:${col};border-radius:2px"></div>`;
      } else {
        const icon = isNight ? item.data.nightIcon : item.data.dayIcon;
        swatchHtml = icon ? `<img src="${icon}" alt="" />` : "•";
      }

      const sub = item.kind === "polygon"
        ? `Poly ${item.key} · Order ${item.data.drawOrder}`
        : item.kind === "line"
          ? `Line ${item.key} · W${item.data.lineWidth} (${item.data.patternInfo?.kind || "solid"})`
          : `Point ${item.key} · ${item.data.width}×${item.data.height}`;

      row.innerHTML = `
        <div class="typ-swatch">${swatchHtml}</div>
        <div class="typ-meta">
          <div class="typ-label">${lbl || item.key}</div>
          <div class="typ-code">${sub}</div>
        </div>
      `;
      row.addEventListener("click", () => {
        tab.highlightedType = tab.highlightedType === item.key ? null : item.key;
        renderTypPanel(tab);
        renderAllCanvases();
      });
      box.appendChild(row);
    }
  }

  function renderImgInfoPanel(tab) {
    const m = tab.meta;
    const [w, s, e, n] = m.bbox;
    $("img-meta-kv").innerHTML = `
      <span class="kv-k">Description</span><span class="kv-v">${m.description || "-"}</span>
      <span class="kv-k">File Size</span><span class="kv-v">${m.fileSize ? fmtBytes(m.fileSize) : "-"}</span>
      <span class="kv-k">Block Size</span><span class="kv-v">${m.blockSize ? fmtBytes(m.blockSize) : "-"}</span>
      <span class="kv-k">Mapset</span><span class="kv-v">${m.mapsetName || "-"}</span>
      <span class="kv-k">FID / PID</span><span class="kv-v">${m.typ.fid} / ${m.typ.pid}</span>
      <span class="kv-k">Codepage</span><span class="kv-v">${m.codepages.join(", ") || m.typ.codepage}</span>
      <span class="kv-k">Tiles</span><span class="kv-v">${m.tileCount.toLocaleString()}</span>
      <span class="kv-k">Layers</span><span class="kv-v">${m.layers.length}</span>
      <span class="kv-k">BBox W/E</span><span class="kv-v">${w.toFixed(4)} .. ${e.toFixed(4)}</span>
      <span class="kv-k">BBox S/N</span><span class="kv-v">${s.toFixed(4)} .. ${n.toFixed(4)}</span>
    `;
    const sfBox = $("subfiles-list");
    let html = "";
    if (m.subfileSummary && m.subfileSummary.length) {
      html += `<div class="muted-note" style="margin-bottom:5px">${t("subfileSummary", { total: (m.subfileTotalCount || m.subfiles.length).toLocaleString() })}</div>`;
      html += m.subfileSummary
        .map((s) => `<div class="subfile-row"><span>.${s.ext || "(none)"} × ${s.count.toLocaleString()}</span><span>${fmtBytes(s.size)}</span></div>`)
        .join("");
      const lim = (m.subfileTotalCount || 0) > m.subfiles.length ? t("subfileListLimit", { shown: m.subfiles.length }) : "";
      html += `<div class="muted-note" style="margin:8px 0 4px">${t("subfileListHead", { limit: lim })}</div>`;
    }
    html += m.subfiles
      .map((sf) => `<div class="subfile-row"><span>${sf.name}</span><span>${fmtBytes(sf.size)}</span></div>`)
      .join("");
    sfBox.innerHTML = html;
  }

  function switchDrawerTab(name) {
    document.querySelectorAll(".dtab").forEach((b) => b.classList.toggle("active", b.dataset.dtab === name));
    document.querySelectorAll(".dpanel").forEach((p) => p.classList.toggle("active", p.id === `dpanel-${name}`));
  }

  function updateWatchRigScale() {
    const pane = $("fenix-pane");
    if (!pane || pane.offsetParent === null) return;
    const availW = Math.max(300, pane.clientWidth - 20);
    const availH = Math.max(300, pane.clientHeight - 90);
    const fitScale = Math.min(1, availW / 620, availH / 560);
    const effective = state.watchScale <= 1
      ? Math.min(state.watchScale, fitScale)
      : state.watchScale * Math.min(1, fitScale * 1.15);
    elFenixRig.style.transform = `scale(${effective.toFixed(3)})`;
  }

  function setZenMode(enabled) {
    state.zenMode = enabled;
    document.body.classList.toggle("zen-mode", enabled);
    const btn = $("btn-wm-zen");
    if (btn) {
      btn.classList.toggle("active", enabled);
      btn.textContent = enabled ? t("wmZenExit") : t("wmZenEnter");
    }
    if (enabled && !elDrawer.classList.contains("hidden")) {
      elDrawer.classList.add("hidden");
      $("btn-inspector").classList.remove("active");
    }
    requestAnimationFrame(() => {
      updateWatchRigScale();
      renderAllCanvases();
    });
  }

  function setViewMode(mode) {
    state.viewMode = mode;
    if (mode !== "browser" && state.zenMode) setZenMode(false);
    elStage.className = `mode-${mode}`;
    document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    requestAnimationFrame(() => {
      updateWatchRigScale();
      renderAllCanvases();
      const tab = getActiveTab();
      if (tab && needsFeatureRefetch(tab)) fetchFeaturesForTab(tab, true);
    });
  }

  function toggleTheme() {
    const tab = getActiveTab();
    if (!tab) return;
    tab.theme = tab.theme === "day" ? "night" : "day";
    renderTabs();
    syncUIForActiveTab();
    renderAllCanvases();
  }

  // ===== Omnibar Search & Coordinate Jump =====
  let omniSearchTimer = null;

  async function runOmnibarSearch(text) {
    const tab = getActiveTab();
    if (!tab) return;
    const q = text.trim();
    if (!q || q.startsWith("garmin://")) {
      elOmniDrop.classList.add("hidden");
      return;
    }

    // Check lat,lon coordinate pattern
    const coordMatch = q.match(/^(-?\d+(?:\.\d+)?)\s*[,\s]\s*(-?\d+(?:\.\d+)?)$/);
    if (coordMatch) {
      const lat = parseFloat(coordMatch[1]);
      const lon = parseFloat(coordMatch[2]);
      elOmniDrop.innerHTML = `
        <div class="omni-item" data-lat="${lat}" data-lon="${lon}">
          <span class="omni-item-main">${t("omniJump", { lat: lat.toFixed(5), lon: lon.toFixed(5) })}</span>
          <span class="omni-item-sub">Enter</span>
        </div>
      `;
      elOmniDrop.classList.remove("hidden");
      elOmniDrop.firstElementChild.addEventListener("mousedown", () => jumpToLocation(tab, lon, lat));
      return;
    }

    try {
      const res = await fetch(
        `/api/map/search?file=${encodeURIComponent(tab.fileKey)}&q=${encodeURIComponent(q)}&lon=${tab.centerLon.toFixed(5)}&lat=${tab.centerLat.toFixed(5)}`
      );
      const data = await res.json();
      const hits = data.results || [];
      if (!hits.length) {
        elOmniDrop.innerHTML = `<div class="omni-item"><span class="omni-item-sub">${t("omniNoMatch", { q })}</span></div>`;
        elOmniDrop.classList.remove("hidden");
        return;
      }
      elOmniDrop.innerHTML = hits
        .map(
          (h, idx) => `
          <div class="omni-item" data-idx="${idx}">
            <div>
              <div class="omni-item-main">${h.label}</div>
              <div class="omni-item-sub">${h.typLabel || h.type} · P${h.priority}</div>
            </div>
            <span class="omni-item-sub">${h.lat.toFixed(4)}, ${h.lon.toFixed(4)}</span>
          </div>`
        )
        .join("");
      elOmniDrop.classList.remove("hidden");
      elOmniDrop.querySelectorAll(".omni-item").forEach((el) => {
        el.addEventListener("mousedown", () => {
          const h = hits[Number(el.dataset.idx)];
          if (h) jumpToLocation(tab, h.lon, h.lat, 45000);
        });
      });
    } catch (_) {}
  }

  function jumpToLocation(tab, lon, lat, targetScale = null) {
    tab.centerLon = lon;
    tab.centerLat = lat;
    if (targetScale) tab.pxPerDegLat = Math.max(tab.pxPerDegLat, targetScale);
    pushHistory(tab);
    elOmniDrop.classList.add("hidden");
    elOmnibar.blur();
    renderAllCanvases();
    fetchFeaturesForTab(tab, true);
  }

  // ===== File Upload & Discovery =====
  async function refreshFileList(autoOpenFirst = false) {
    try {
      const res = await fetch("/api/files");
      const data = await res.json();
      state.files = data.files || [];
      renderBookmarks();

      if (autoOpenFirst && state.tabs.length === 0) {
        if (state.files.length) {
          createTab(state.files[0]);
        } else {
          setStatus(t("noImgFiles"));
          renderAllCanvases();
        }
      }
    } catch (err) {
      setStatus(`Failed to list files: ${err.message}`);
    }
  }

  async function uploadImgFile(file) {
    if (!file) return;
    setStatus(`Uploading ${file.name} (${fmtBytes(file.size)})...`);
    try {
      const res = await fetch("/api/upload", {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Filename": encodeURIComponent(file.name),
        },
        body: file,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);
      await refreshFileList(false);
      createTab(data.file);
    } catch (err) {
      setStatus(`Upload error: ${err.message}`);
    }
  }

  // ===== Event Wiring =====
  attachCanvasControls(elBrowserCanvas, false);
  attachCanvasControls(elFenixCanvas, true);

  // Navigation toolbar buttons
  $("btn-back").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || tab.historyIdx <= 0) return;
    tab.historyIdx--;
    const snap = tab.history[tab.historyIdx];
    tab.centerLon = snap.lon;
    tab.centerLat = snap.lat;
    tab.pxPerDegLat = snap.scale;
    updateNavButtons();
    renderAllCanvases();
    scheduleFeatureFetch(tab, 40);
  });

  $("btn-forward").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || tab.historyIdx >= tab.history.length - 1) return;
    tab.historyIdx++;
    const snap = tab.history[tab.historyIdx];
    tab.centerLon = snap.lon;
    tab.centerLat = snap.lat;
    tab.pxPerDegLat = snap.scale;
    updateNavButtons();
    renderAllCanvases();
    scheduleFeatureFetch(tab, 40);
  });

  $("btn-reload").addEventListener("click", () => {
    const tab = getActiveTab();
    if (tab) loadTabMeta(tab, true);
  });

  $("btn-home").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab) return;
    fitTabToBbox(tab, true);
    renderAllCanvases();
    fetchFeaturesForTab(tab, true);
  });

  // View mode switcher
  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setViewMode(btn.dataset.mode));
  });

  // Language switcher (JP / EN)
  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.addEventListener("click", () => setLang(btn.dataset.lang));
  });

  // Sync View toggle
  function toggleSyncView() {
    state.syncView = !state.syncView;
    const btn = $("btn-sync-view");
    if (btn) btn.classList.toggle("night-active", state.syncView);
    setStatus(state.syncView ? t("syncOn") : t("syncOff"));
  }
  $("btn-sync-view").addEventListener("click", toggleSyncView);

  // Theme toggle
  $("btn-theme").addEventListener("click", toggleTheme);

  // Inspector drawer toggle
  $("btn-inspector").addEventListener("click", () => {
    const hidden = elDrawer.classList.toggle("hidden");
    $("btn-inspector").classList.toggle("active", !hidden);
    requestAnimationFrame(() => renderAllCanvases());
  });

  // Drawer tabs
  document.querySelectorAll(".dtab").forEach((btn) => {
    btn.addEventListener("click", () => switchDrawerTab(btn.dataset.dtab));
  });

  // Layer bulk toggle
  $("btn-layers-all").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || !tab.meta) return;
    tab.meta.layers.forEach((ly) => tab.layerVisible.set(ly.priority, true));
    renderLayersPanel(tab);
    renderAllCanvases();
  });
  $("btn-layers-none").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || !tab.meta) return;
    tab.meta.layers.forEach((ly) => tab.layerVisible.set(ly.priority, false));
    renderLayersPanel(tab);
    renderAllCanvases();
  });

  // Floating browser map buttons (GSI Web Map style)
  document.querySelectorAll(".fc-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = getActiveTab();
      if (!tab) return;
      const act = btn.dataset.action;
      if (act === "zoom-in") zoomByFactor(tab, 1.5);
      else if (act === "zoom-out") zoomByFactor(tab, 1 / 1.5);
      else if (act === "fit") {
        fitTabToBbox(tab, true);
        renderAllCanvases();
        fetchFeaturesForTab(tab, true);
      } else if (act === "theme") {
        toggleTheme();
      } else if (act === "crosshair") {
        state.showCrosshair = !state.showCrosshair;
        $("browser-crosshair").classList.toggle("hidden", !state.showCrosshair);
        btn.classList.toggle("active", state.showCrosshair);
      } else if (act === "to-fenix") {
        setViewMode("fenix8");
      }
    });
  });

  // Web Map top-left quick controls
  $("webmap-file-select").addEventListener("change", (e) => {
    const f = state.files.find((x) => x.key === e.target.value);
    if (f) openOrSwitchToFile(f, false);
  });

  $("btn-wm-layers").addEventListener("click", (e) => {
    e.stopPropagation();
    const pop = $("wm-layers-popover");
    const hidden = pop.classList.toggle("hidden");
    $("btn-wm-layers").classList.toggle("active", !hidden);
  });
  document.addEventListener("click", (e) => {
    const pop = $("wm-layers-popover");
    if (pop && !pop.classList.contains("hidden") && !e.target.closest(".wm-layer-wrap")) {
      pop.classList.add("hidden");
      $("btn-wm-layers").classList.remove("active");
    }
  });

  $("btn-wm-zen").addEventListener("click", () => setZenMode(!state.zenMode));

  $("browser-level-badge").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab || !tab.meta) return;
    const maxB = Math.max(...tab.meta.availableBits);
    tab.lockedBits = tab.lockedBits === maxB ? null : maxB;
    renderBitsSelector(tab);
    fetchFeaturesForTab(tab, true);
  });

  // Fenix 8 physical hardware buttons
  document.querySelectorAll(".hw-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = getActiveTab();
      if (!tab) return;
      const hw = btn.dataset.hw;
      if (hw === "light") toggleTheme();
      else if (hw === "up") zoomByFactor(tab, 1.5);
      else if (hw === "down") zoomByFactor(tab, 1 / 1.5);
      else if (hw === "start") {
        state.options.hud = !state.options.hud;
        $("opt-hud").checked = state.options.hud;
        updateHud(tab);
      } else if (hw === "back") {
        fitTabToBbox(tab, true);
        renderAllCanvases();
        fetchFeaturesForTab(tab, true);
      }
    });
  });

  // Fenix watch display zoom (実寸風 / 0.75x / 1:1 / 1.25x)
  document.querySelectorAll("[data-watch-scale]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.watchScale = parseFloat(btn.dataset.watchScale);
      updateWatchRigScale();
      document.querySelectorAll("[data-watch-scale]").forEach((b) => b.classList.toggle("active", b === btn));
    });
  });

  // Line width DPI scale mode (Auto / Fenix 2x / Bmp 0.5x / Raw 1:1)
  document.querySelectorAll("[data-line-scale]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.lineScaleMode = btn.dataset.lineScale;
      document.querySelectorAll("[data-line-scale]").forEach((b) => b.classList.toggle("active", b === btn));
      renderAllCanvases();
    });
  });

  // Options checkboxes
  const bindOpt = (id, key, refetch = false) => {
    $(id).addEventListener("change", (e) => {
      state.options[key] = e.target.checked;
      const tab = getActiveTab();
      if (refetch && tab) {
        fetchFeaturesForTab(tab, true);
      } else {
        renderAllCanvases();
      }
    });
  };
  bindOpt("opt-labels", "labels");
  bindOpt("opt-icons", "icons");
  bindOpt("opt-patterns", "patterns");
  bindOpt("opt-contour-meters", "contourMeters");
  bindOpt("opt-hud", "hud");
  bindOpt("opt-watch-ring", "watchRing");
  bindOpt("opt-subdivs", "subdivs", true);
  bindOpt("opt-nolabel", "showNoLabel");

  // TYP search & filters
  $("typ-search").addEventListener("input", (e) => {
    state.typSearch = e.target.value;
    renderTypPanel(getActiveTab());
  });
  document.querySelectorAll("[data-typ-kind]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.typFilterKind = btn.dataset.typKind;
      document.querySelectorAll("[data-typ-kind]").forEach((b) => b.classList.toggle("active", b === btn));
      renderTypPanel(getActiveTab());
    });
  });
  $("btn-typ-clear-hl").addEventListener("click", () => {
    const tab = getActiveTab();
    if (!tab) return;
    tab.highlightedType = null;
    renderTypPanel(tab);
    renderAllCanvases();
  });

  // Omnibar events
  elOmnibar.addEventListener("focus", () => {
    elOmnibar.select();
    elOmniClear.classList.remove("hidden");
  });
  elOmnibar.addEventListener("blur", () => {
    setTimeout(() => {
      elOmniDrop.classList.add("hidden");
      elOmniClear.classList.add("hidden");
      const tab = getActiveTab();
      if (tab) updateOmnibarFromTab(tab);
    }, 150);
  });
  elOmnibar.addEventListener("input", () => {
    if (omniSearchTimer) clearTimeout(omniSearchTimer);
    omniSearchTimer = setTimeout(() => runOmnibarSearch(elOmnibar.value), 180);
  });
  elOmnibar.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const first = elOmniDrop.querySelector(".omni-item");
      if (first) first.dispatchEvent(new MouseEvent("mousedown"));
    } else if (e.key === "Escape") {
      elOmnibar.blur();
    }
  });
  elOmniClear.addEventListener("mousedown", (e) => {
    e.preventDefault();
    elOmnibar.value = "";
    elOmnibar.focus();
  });

  // New Tab Modal
  $("btn-new-tab").addEventListener("click", () => {
    elModalFiles.innerHTML = "";
    for (const f of state.files) {
      const btn = document.createElement("button");
      btn.className = "modal-file-btn";
      btn.innerHTML = `<span>🗺 ${f.name}</span><span class="typ-code">${fmtBytes(f.size)}</span>`;
      btn.addEventListener("click", () => {
        elFileModal.classList.add("hidden");
        createTab(f);
      });
      elModalFiles.appendChild(btn);
    }
    elFileModal.classList.remove("hidden");
  });
  $("btn-modal-close").addEventListener("click", () => elFileModal.classList.add("hidden"));
  elFileModal.addEventListener("click", (e) => {
    if (e.target === elFileModal) elFileModal.classList.add("hidden");
  });

  // File upload button & Drag-and-Drop
  $("btn-upload").addEventListener("click", () => $("file-input").click());
  $("file-input").addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) {
      uploadImgFile(e.target.files[0]);
      e.target.value = "";
    }
  });
  $("btn-refresh-files").addEventListener("click", () => refreshFileList(false));

  let dragDepth = 0;
  window.addEventListener("dragenter", (e) => {
    e.preventDefault();
    dragDepth++;
    elDropOverlay.classList.remove("hidden");
  });
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) elDropOverlay.classList.add("hidden");
  });
  window.addEventListener("drop", (e) => {
    e.preventDefault();
    dragDepth = 0;
    elDropOverlay.classList.add("hidden");
    const file = e.dataTransfer?.files?.[0];
    if (file) uploadImgFile(file);
  });

  // Keyboard shortcuts
  window.addEventListener("keydown", (e) => {
    if (document.activeElement && (document.activeElement.tagName === "INPUT" || document.activeElement.tagName === "TEXTAREA")) {
      return;
    }
    const tab = getActiveTab();
    if (e.key === "1") setViewMode("browser");
    else if (e.key === "2") setViewMode("fenix8");
    else if (e.key === "3") setViewMode("split");
    else if (e.key === "f" || e.key === "F") {
      if (state.viewMode !== "browser") setViewMode("browser");
      setZenMode(!state.zenMode);
    } else if (e.key === "Escape" && state.zenMode) {
      setZenMode(false);
    } else if (e.key === "s" || e.key === "S") {
      toggleSyncView();
    } else if (e.key === "l" || e.key === "L") {
      setLang(state.lang === "ja" ? "en" : "ja");
    } else if (e.key === "d" || e.key === "D") toggleTheme();
    else if (e.key === "m" || e.key === "M") {
      const order = ["browser", "fenix8", "split"];
      setViewMode(order[(order.indexOf(state.viewMode) + 1) % order.length]);
    } else if (e.key === "g" || e.key === "G") {
      state.options.subdivs = !state.options.subdivs;
      $("opt-subdivs").checked = state.options.subdivs;
      if (tab) fetchFeaturesForTab(tab, true);
    } else if (e.key === "r" || e.key === "R") {
      if (tab) loadTabMeta(tab, true);
    } else if (e.key === "i" || e.key === "I") {
      $("btn-inspector").click();
    } else if (e.key === "+" || e.key === "=") {
      zoomByFactor(tab, 1.4);
    } else if (e.key === "-") {
      zoomByFactor(tab, 1 / 1.4);
    } else if (e.key === "0") {
      $("btn-home").click();
    } else if (e.key === "ArrowLeft" && tab) {
      tab.centerLon -= 80 / (tab.pxPerDegLat * Math.cos((tab.centerLat * Math.PI) / 180));
      renderAllCanvases();
      scheduleFeatureFetch(tab, 80);
    } else if (e.key === "ArrowRight" && tab) {
      tab.centerLon += 80 / (tab.pxPerDegLat * Math.cos((tab.centerLat * Math.PI) / 180));
      renderAllCanvases();
      scheduleFeatureFetch(tab, 80);
    } else if (e.key === "ArrowUp" && tab) {
      tab.centerLat += 80 / tab.pxPerDegLat;
      renderAllCanvases();
      scheduleFeatureFetch(tab, 80);
    } else if (e.key === "ArrowDown" && tab) {
      tab.centerLat -= 80 / tab.pxPerDegLat;
      renderAllCanvases();
      scheduleFeatureFetch(tab, 80);
    }
  });

  window.addEventListener("resize", () => {
    updateWatchRigScale();
    renderAllCanvases();
  });

  // ===== Boot =====
  applyI18n();
  updateWatchRigScale();
  refreshFileList(true);
})();
