
// ====== 設定 ======
const DEFAULT_LAT = 39.718877;   // 盛岡駅
const DEFAULT_LNG = 141.132545;
const RADIUS_KM = 10;           // 施設検索の半径（必要に応じて変更）
const kindSelect = document.getElementById("kind"); // 任意（無ければ null）
const deptSelect = document.getElementById("dept");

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


// 複数選択の値を配列で取得
function getSelectedDepts() {
	// const options = Array.from(deptSelect.selectedOptions);
	// return options.map(opt => opt.value).filter(v => v !== ""); // 空は除外
	const options = Array.from(document.querySelectorAll(".dept-check:checked"));
	return options.map(opt => opt.value).filter(v => v !== "");
}

// ====== 共通：施設取得＋描画（複数診療科対応） ======
function loadFacilities(lat, lng, radiusKm = RADIUS_KM, kind = "", depts = []) {
	facilityLayer.clearLayers();

	// let url = `/api/simple/nearby?lat=${lat}&lng=${lng}&radius_km=${radiusKm}`;
	// if (kind) url += `&kind=${encodeURIComponent(kind)}`;
	// if (depts.length > 0) url += `&dept=${encodeURIComponent(depts.join(","))}`;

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
			if (d.lat != null && d.lng != null) {
				const urlHtml = d.url
					? `<a href="${d.url}" target="_blank" rel="noopener noreferrer">${new URL(d.url).hostname}</a><br>`
					: "";
				L.marker([d.lat, d.lng])
					.bindPopup(`
            <b>${d.name_kana || ""}${d.name ? `（${d.name}）` : ""}</b><br>
            ${d.romaji ? `${d.romaji}<br>` : ""}
            ${d.dept_name ? `【${d.dept_name}】<br>` : ""}
            ${urlHtml}${d.addr || ""}
          `)
					.addTo(facilityLayer);
			}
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
document.addEventListener("change", (e) => {
	if (e.target.classList.contains("dept-check")) {
		const selectedDepts = getSelectedDepts();
		loadFacilities(
			lastCenter.lat,
			lastCenter.lng,
			RADIUS_KM,
			kindSelect?.value || "",
			selectedDepts
		);
	}
});
// // ▼ 診療科変更時
// deptSelect?.addEventListener("change", () => {
// 	const selectedDepts = getSelectedDepts();
// 	loadFacilities(lastCenter.lat, lastCenter.lng, RADIUS_KM, kindSelect?.value || "", selectedDepts);
// });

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