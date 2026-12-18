(function () {
  "use strict";

  function showToast(message) {
    let toast = document.getElementById("sh-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "sh-toast";
      toast.className = "toast";
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => toast.classList.remove("show"), 2600);
  }

  // Mobile nav toggle
  const navToggle = document.getElementById("navToggle");
  const navLinks = document.getElementById("navLinks");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", () => {
      const open = navLinks.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(open));
    });
  }

  // Progressive enhancement: AJAX add-to-cart forms
  document.querySelectorAll("form.js-add-cart").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector("button[type='submit']");
      if (btn) btn.disabled = true;
      try {
        const res = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
          },
          body: new FormData(form),
        });
        const data = await res.json();
        if (data.ok) {
          document.querySelectorAll(".js-cart-count").forEach((el) => {
            el.textContent = data.cart_count;
          });
          showToast(data.message || "Added to bag!");
        } else {
          showToast(data.message || "Could not add item.");
        }
      } catch (_err) {
        form.submit();
      } finally {
        if (btn) btn.disabled = false;
      }
    });
  });

  // Checkout order_type field toggling
  const orderTypeSelect = document.getElementById("id_order_type");
  const addressGroup = document.getElementById("deliveryAddressGroup");
  const tableGroup = document.getElementById("tableNumberGroup");
  function syncOrderTypeFields() {
    if (!orderTypeSelect) return;
    const val = orderTypeSelect.value;
    if (addressGroup) addressGroup.style.display = val === "delivery" ? "block" : "none";
    if (tableGroup) tableGroup.style.display = val === "dine_in" ? "block" : "none";
  }
  if (orderTypeSelect) {
    orderTypeSelect.addEventListener("change", syncOrderTypeFields);
    syncOrderTypeFields();
  }

  // Reservation live slot availability picker
  const dateInput = document.getElementById("id_date");
  const timeSelect = document.getElementById("id_time_slot");
  const slotContainer = document.getElementById("liveSlotGrid");
  async function loadSlots() {
    if (!dateInput || !slotContainer || !dateInput.value) return;
    slotContainer.innerHTML = "<span class='muted text-sm'>Checking available tables...</span>";
    try {
      const res = await fetch(`/api/reservations/availability/?date=${encodeURIComponent(dateInput.value)}`);
      const data = await res.json();
      if (!data.slots) {
        slotContainer.innerHTML = "";
        return;
      }
      slotContainer.innerHTML = "";
      data.slots.forEach((slot) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "slot-chip" + (slot.available ? "" : " full") + (timeSelect && timeSelect.value === slot.value ? " selected" : "");
        chip.disabled = !slot.available;
        chip.innerHTML = `<strong>${slot.label}</strong><span>${slot.available ? slot.remaining_seats + " seats left" : "Full"}</span>`;
        chip.addEventListener("click", () => {
          if (timeSelect) timeSelect.value = slot.value;
          slotContainer.querySelectorAll(".slot-chip").forEach((c) => c.classList.remove("selected"));
          chip.classList.add("selected");
        });
        slotContainer.appendChild(chip);
      });
    } catch (_err) {
      slotContainer.innerHTML = "";
    }
  }
  if (dateInput && slotContainer) {
    dateInput.addEventListener("change", loadSlots);
    if (timeSelect) {
      timeSelect.addEventListener("change", () => {
        loadSlots();
      });
    }
    loadSlots();
  }

  // PWA Service Worker registration & Install App prompt
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
    });
  }

  let deferredInstallPrompt = null;
  const installBtn = document.getElementById("installAppBtn");
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredInstallPrompt = e;
    if (installBtn) installBtn.style.display = "inline-flex";
  });

  if (installBtn) {
    installBtn.addEventListener("click", async () => {
      if (!deferredInstallPrompt) return;
      deferredInstallPrompt.prompt();
      const { outcome } = await deferredInstallPrompt.userChoice;
      deferredInstallPrompt = null;
      installBtn.style.display = "none";
      if (outcome === "accepted") showToast("ZAYORA. App installed!");
    });
  }

  window.addEventListener("appinstalled", () => {
    deferredInstallPrompt = null;
    if (installBtn) installBtn.style.display = "none";
  });
})();
