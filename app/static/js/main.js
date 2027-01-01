// Shared CSRF helper for AJAX / fetch calls
function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : "";
}

// Reusable Leaflet map pin picker for report_lost, report_found, move_item, submit_claim
function initPinPicker(mapId, latInputId, lngInputId, locateBtnId, defaultCoords = [22.5726, 88.3639]) {
  const mapEl = document.getElementById(mapId);
  if (!mapEl || typeof L === "undefined") return;

  const map = L.map(mapId).setView(defaultCoords, 15);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(map);

  const marker = L.marker(defaultCoords, { draggable: true }).addTo(map);

  function updateCoords(lat, lng) {
    document.getElementById(latInputId).value = lat.toFixed(6);
    document.getElementById(lngInputId).value = lng.toFixed(6);
    marker.setLatLng([lat, lng]);
    map.setView([lat, lng], 16);
  }

  map.on("click", (e) => updateCoords(e.latlng.lat, e.latlng.lng));
  marker.on("dragend", () => {
    const pos = marker.getLatLng();
    updateCoords(pos.lat, pos.lng);
  });

  const btn = document.getElementById(locateBtnId);
  if (btn) {
    btn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        alert("Geolocation is not supported by your browser.");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => updateCoords(pos.coords.latitude, pos.coords.longitude),
        () => alert("Location permission denied. Please click the map to drop a pin.")
      );
    });
  }
}

// Image upload preview
function initImagePreview(inputId, previewId) {
  const input = document.getElementById(inputId);
  const preview = document.getElementById(previewId);
  if (!input || !preview) return;

  input.addEventListener("change", () => {
    const file = input.files[0];
    if (!file) {
      preview.classList.add("d-none");
      return;
    }
    const reader = new FileReader();
    reader.onload = (e) => {
      preview.src = e.target.result;
      preview.classList.remove("d-none");
    };
    reader.readAsDataURL(file);
  });
}

// Dynamic Q&A row builder for report_found.html
function addQaRow(containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;
  const row = document.createElement("div");
  row.className = "row g-2 mb-2 qa-row";
  row.innerHTML = `
    <div class="col-md-6">
      <input type="text" name="questions[]" class="form-control" placeholder="Private question (e.g. Lockscreen wallpaper?)" required>
    </div>
    <div class="col-md-5">
      <input type="text" name="answers[]" class="form-control" placeholder="Correct answer" required>
    </div>
    <div class="col-md-1 d-grid">
      <button type="button" class="btn btn-outline-danger" onclick="this.closest('.qa-row').remove()">&times;</button>
    </div>
  `;
  container.appendChild(row);
}

// Crowd-confirm vote ("still_here" / "gone") within 100 m
function submitLocationVote(itemId, voteType, statusElId) {
  const statusEl = document.getElementById(statusElId);
  if (!navigator.geolocation) {
    statusEl.textContent = "Geolocation unavailable.";
    return;
  }
  statusEl.textContent = "Checking distance...";
  navigator.geolocation.getCurrentPosition(async (pos) => {
    const res = await fetch(`/item/${itemId}/confirm`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken()
      },
      body: JSON.stringify({
        vote: voteType,
        latitude: pos.coords.latitude,
        longitude: pos.coords.longitude
      })
    });
    const data = await res.json();
    statusEl.textContent = res.ok ? `Recorded (${data.distance_m} m away)` : data.error;
  }, () => {
    statusEl.textContent = "Location permission denied.";
  });
}