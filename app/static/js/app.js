document.addEventListener("DOMContentLoaded", () => {
    // Mobile sidebar toggle
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const toggleBtn = document.getElementById("sidebarToggle");

    if (toggleBtn && sidebar && backdrop) {
        const closeSidebar = () => {
            sidebar.classList.remove("show");
            backdrop.classList.remove("show");
        };
        toggleBtn.addEventListener("click", () => {
            sidebar.classList.toggle("show");
            backdrop.classList.toggle("show");
        });
        backdrop.addEventListener("click", closeSidebar);
    }

    // Bootstrap client-side validation
    document.querySelectorAll(".needs-validation").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add("was-validated");
        });
    });

    // Reusable Bootstrap confirmation modal for data-confirm forms
    const confirmModalEl = document.getElementById("confirmActionModal");
    if (confirmModalEl && window.bootstrap) {
        const confirmModal = new bootstrap.Modal(confirmModalEl);
        const confirmBody = document.getElementById("confirmActionBody");
        const confirmBtn = document.getElementById("confirmActionSubmit");
        let pendingForm = null;

        document.querySelectorAll("form[data-confirm]").forEach((form) => {
            form.addEventListener("submit", (e) => {
                if (form.dataset.confirmed === "true") {
                    return;
                }
                e.preventDefault();
                pendingForm = form;
                confirmBody.textContent = form.dataset.confirm || "Are you sure you want to proceed?";
                confirmModal.show();
            });
        });

        confirmBtn?.addEventListener("click", () => {
            if (pendingForm) {
                pendingForm.dataset.confirmed = "true";
                pendingForm.submit();
            }
        });
    }

    // Dynamic Meter Reading Lookup & Consumption Calculator
    const meterSelect = document.getElementById("readingMeterSelect");
    const prevInput = document.getElementById("previousReadingInput");
    const currInput = document.getElementById("currentReadingInput");
    const unitsPreview = document.getElementById("unitsConsumedPreview");
    const amountPreview = document.getElementById("estimatedAmountPreview");
    let activeTariffRate = 0;

    function updateReadingPreview() {
        if (!prevInput || !currInput || !unitsPreview) return;
        const prev = parseFloat(prevInput.value);
        const curr = parseFloat(currInput.value);
        if (!Number.isNaN(prev) && !Number.isNaN(curr) && curr >= prev) {
            const units = curr - prev;
            unitsPreview.textContent = `${units.toFixed(2)} kWh`;
            if (amountPreview) {
                const est = units * activeTariffRate;
                amountPreview.textContent = est.toFixed(2);
            }
        } else {
            unitsPreview.textContent = "0.00 kWh";
            if (amountPreview) amountPreview.textContent = "0.00";
        }
    }

    if (meterSelect) {
        const fetchPrevReading = async (meterId) => {
            if (!meterId) return;
            try {
                const res = await fetch(`/readings/api/meter/${meterId}/previous`);
                if (!res.ok) return;
                const data = await res.json();
                if (prevInput) prevInput.value = data.previous_reading;
                activeTariffRate = parseFloat(data.price_per_kwh || "0");
                const tariffHint = document.getElementById("readingTariffHint");
                if (tariffHint) {
                    tariffHint.textContent = data.tariff_name
                        ? `${data.tariff_name} (${data.price_per_kwh}/kWh)`
                        : "";
                }
                updateReadingPreview();
            } catch (err) {
                console.error("Failed to fetch previous reading:", err);
            }
        };

        meterSelect.addEventListener("change", (e) => fetchPrevReading(e.target.value));
        if (meterSelect.value) {
            fetchPrevReading(meterSelect.value);
        }
        prevInput?.addEventListener("input", updateReadingPreview);
        currInput?.addEventListener("input", updateReadingPreview);
    }

    // Payment form helpers (prefill balance & toggle Mobile Money / ref requirements)
    const billSelect = document.getElementById("paymentBillSelect");
    const payAmountInput = document.getElementById("paymentAmountInput");
    const methodSelect = document.getElementById("paymentMethodSelect");
    const refInput = document.getElementById("transactionRefInput");
    const phoneInput = document.getElementById("payerPhoneInput");
    const refRequiredBadge = document.getElementById("refRequiredBadge");
    const phoneRequiredBadge = document.getElementById("phoneRequiredBadge");

    if (billSelect && payAmountInput) {
        const syncBalance = () => {
            const opt = billSelect.options[billSelect.selectedIndex];
            if (opt && opt.dataset.balance) {
                payAmountInput.value = opt.dataset.balance;
                payAmountInput.max = opt.dataset.balance;
            }
        };
        billSelect.addEventListener("change", syncBalance);
        if (billSelect.value && !payAmountInput.value) {
            syncBalance();
        }
    }

    if (methodSelect) {
        const syncMethodFields = () => {
            const opt = methodSelect.options[methodSelect.selectedIndex];
            const code = opt?.dataset.code || "";
            const reqRef = opt?.dataset.requiresRef === "true";
            if (refInput) refInput.required = reqRef;
            if (phoneInput) phoneInput.required = code === "mobile_money";
            if (refRequiredBadge) refRequiredBadge.classList.toggle("d-none", !reqRef);
            if (phoneRequiredBadge) phoneRequiredBadge.classList.toggle("d-none", code !== "mobile_money");
        };
        methodSelect.addEventListener("change", syncMethodFields);
        syncMethodFields();
    }

    // Customer portal account toggle
    const portalToggle = document.getElementById("createPortalAccount");
    const portalFields = document.getElementById("portalAccountFields");
    if (portalToggle && portalFields) {
        const syncPortalFields = () => {
            portalFields.classList.toggle("d-none", !portalToggle.checked);
        };
        portalToggle.addEventListener("change", syncPortalFields);
        syncPortalFields();
    }
});
