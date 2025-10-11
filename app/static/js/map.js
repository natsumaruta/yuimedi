
// ====== 設定 ======
const DEFAULT_LAT = 39.718877;   // 盛岡駅
const DEFAULT_LNG = 141.132545;
const RADIUS_KM = 10;           // 施設検索の半径（必要に応じて変更）
const kindSelect = document.getElementById("kind"); // 任意（無ければ null）

// ====== 地図初期化 ======
const map = L.map("map").setView([DEFAULT_LAT, DEFAULT_LNG], 13);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
	maxZoom: 19,
	attribution: '&copy; <a href="http://www.openstreetmap.org/copyright">OpenStreetMap</a>'
}).addTo(map);

// マーカー管理
const facilityLayer = L.layerGroup().addTo(map); // 施設ピン用
let userMarker = null;                            // 現在地ピン
let lastCenter = { lat: DEFAULT_LAT, lng: DEFAULT_LNG }; // 直近の中心（再検索に使う）


// ====== 共通：施設取得＋描画（複数診療科対応） ======
function loadFacilities(lat, lng, radiusKm = RADIUS_KM, kind = "", depts = []) {
	facilityLayer.clearLayers();

	let url = `/api/simple/nearby?lat=${lat}&lng=${lng}&radius_km=${radiusKm}`;
	if (kind) url += `&kind=${encodeURIComponent(kind)}`;
	if (Array.isArray(depts) && depts.length > 0) {
		url += `&dept=${encodeURIComponent(depts.join(","))}`;
	}

	console.log("fetch:", url); // デバッグ


fetch(url).then(res => {
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}).then(data => {
  data.forEach(d => {
    if (d.lat == null || d.lng == null) return;

    // URL: スキーム補完はサーバ側で済んでいる前提、念のためhostname抽出はtry/catchで
    let urlHtml = "";
    if (d.url) {
      let host = d.url;
      try { host = new URL(d.url).hostname; } catch { /* そのまま使う */ }
      urlHtml = `<a href="${d.url}" target="_blank" rel="noopener noreferrer">${host}</a>`;
    }

    // 診療科: depts(配列) or dept_name(単一) のどちらでもOK
    const deptText = Array.isArray(d.depts) && d.depts.length
      ? `【${d.depts.join("・")}】`
      : (d.dept_name ? `【${d.dept_name}】` : "");

    // 行を配列で管理して <br> をきれいに
    const lines = [
      d.name_kana || d.name ? `<b>${d.name_kana || ""}${d.name ? `（${d.name}）` : ""}</b>` : "",
      d.romaji || "",
      deptText,
      urlHtml,
      d.addr || ""
    ].filter(Boolean).join("<br>");

    L.marker([d.lat, d.lng])
      .bindPopup(lines, { maxWidth: 260 })
      .addTo(facilityLayer);
  });
}).catch(err => {
  console.error("施設データ取得エラー:", err);
  alert("医療機関情報の取得に失敗しました");
});
}

// ▼ 種別変更時
kindSelect?.addEventListener("change", () => {
	const selectedDepts = getSelectedDepts();
	loadFacilities(lastCenter.lat, lastCenter.lng, RADIUS_KM, kindSelect.value, selectedDepts);
});

// ▼ 診療科チェックボックス変更時
document.addEventListener("click", (e) => {
	const btn = e.target.closest(".dept-btn");
	if (!btn) return;

	const active = btn.classList.toggle("is-active");
	btn.setAttribute("aria-pressed", active ? "true" : "false");

	loadFacilities(
		lastCenter.lat,
		lastCenter.lng,
		RADIUS_KM,
		kindSelect?.value || "",
		getSelectedDepts()
	);
});


// ====== ボタン：現在地取得 → ピン＋施設再描画 ======
document.getElementById("btn").onclick = () => {
	navigator.geolocation.getCurrentPosition(
		pos => {
			const lat = pos.coords.latitude;
			const lng = pos.coords.longitude;
			setUserLocation(lat, lng);
			loadFacilities(lat, lng, RADIUS_KM, kindSelect?.value || "", getSelectedDepts());
			const latEl = document.getElementById("latitude");
			const lngEl = document.getElementById("longitude");
			if (latEl) latEl.textContent = lat;
			if (lngEl) lngEl.textContent = lng;
		},
		err => {
			console.warn("位置情報エラー:", err);
			alert("現在地が取得できませんでした。デフォルト位置で表示します。");
			if (!userMarker) {
				userMarker = L.marker([DEFAULT_LAT, DEFAULT_LNG]).addTo(map).bindPopup("デフォルト位置");
			}
			loadFacilities(DEFAULT_LAT, DEFAULT_LNG, RADIUS_KM, kindSelect?.value || "", getSelectedDepts());
		},
		{ enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 }
	);
};

// ====== 初期表示 ======
loadFacilities(DEFAULT_LAT, DEFAULT_LNG, RADIUS_KM, kindSelect?.value || "", getSelectedDepts());