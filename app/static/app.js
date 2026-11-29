document.addEventListener("DOMContentLoaded", () => {
    // 1. Odpočet pauzy (Rest Timer)
    const panel = document.getElementById("panel-odpoctu");
    const displej = document.getElementById("casovac-displej");
    const vstupMin = document.getElementById("casovac-minuty");
    const vstupSek = document.getElementById("casovac-sekundy");
    const btnNastavit = document.getElementById("btn-nastavit-cas");
    const btnToggle = document.getElementById("btn-toggle-timer");
    const btnMinus15 = document.getElementById("btn-minus-15");
    const btnPlus15 = document.getElementById("btn-plus-15");
    const btnSkip = document.getElementById("btn-skip-timer");

    let zbyvaSekund = panel ? parseInt(panel.dataset.defaultSeconds || "90", 10) : 90;
    let bezi = false;
    let intervalId = null;

    function synchronizujPoleCasu() {
        if (!vstupMin || !vstupSek) return;
        const bezpecne = Math.max(0, zbyvaSekund);
        vstupMin.value = Math.floor(bezpecne / 60);
        vstupSek.value = bezpecne % 60;
    }

    function vykresliCas() {
        if (!displej) return;
        if (zbyvaSekund <= 0) {
            displej.textContent = "00:00 – Pauza u konce!";
            synchronizujPoleCasu();
            return;
        }
        const minuty = Math.floor(zbyvaSekund / 60);
        const sekundy = zbyvaSekund % 60;
        const mm = String(minuty).padStart(2, "0");
        const ss = String(sekundy).padStart(2, "0");
        displej.textContent = `${mm}:${ss}`;
        synchronizujPoleCasu();
    }

    function zastavInterval() {
        if (intervalId !== null) {
            clearInterval(intervalId);
            intervalId = null;
        }
        bezi = false;
        if (btnToggle) btnToggle.textContent = "Pokračovat";
    }

    function spustInterval() {
        zastavInterval();
        if (zbyvaSekund <= 0) {
            zbyvaSekund = panel ? parseInt(panel.dataset.defaultSeconds || "90", 10) : 90;
        }
        bezi = true;
        if (btnToggle) btnToggle.textContent = "Pozastavit";
        vykresliCas();

        intervalId = setInterval(() => {
            zbyvaSekund -= 1;
            vykresliCas();
            if (zbyvaSekund <= 0) {
                zbyvaSekund = 0;
                zastavInterval();
            }
        }, 1000);
    }

    if (btnToggle) {
        btnToggle.addEventListener("click", () => {
            if (bezi) {
                zastavInterval();
            } else {
                spustInterval();
            }
        });
    }

    if (btnNastavit) {
        btnNastavit.addEventListener("click", () => {
            const min = Math.max(0, parseInt(vstupMin ? vstupMin.value : "0", 10) || 0);
            const sek = Math.max(0, Math.min(59, parseInt(vstupSek ? vstupSek.value : "0", 10) || 0));
            zbyvaSekund = min * 60 + sek;
            vykresliCas();
        });
    }

    if (btnMinus15) {
        btnMinus15.addEventListener("click", () => {
            zbyvaSekund = Math.max(0, zbyvaSekund - 15);
            vykresliCas();
        });
    }

    if (btnPlus15) {
        btnPlus15.addEventListener("click", () => {
            zbyvaSekund += 15;
            vykresliCas();
        });
    }

    if (btnSkip) {
        btnSkip.addEventListener("click", () => {
            zbyvaSekund = 0;
            zastavInterval();
            if (panel) panel.classList.add("skryto");
        });
    }

    vykresliCas();
    if (panel && panel.dataset.autostart === "1") {
        panel.classList.remove("skryto");
        spustInterval();
    }

    // 2. Rychlé přeskočení na jiný cvik (např. obsazený stroj)
    const vyberCviku = document.getElementById("vyber-cviku");
    if (vyberCviku) {
        vyberCviku.addEventListener("change", () => {
            const logId = vyberCviku.dataset.logId;
            const cilStep = vyberCviku.value;
            window.location.href = `/workouts/active/${logId}?step=${cilStep}`;
        });
    }

    // 3. Kalkulačka kotoučů na 20kg osu
    const vstupVaha = document.getElementById("cilova-vaha");
    const vystupKotouce = document.getElementById("vypocet-kotoucu");
    const dostupneKotouce = [25, 20, 15, 10, 5, 2.5, 1.25];

    function spocitejKotouce() {
        if (!vstupVaha || !vystupKotouce) return;
        const celkem = parseFloat(vstupVaha.value);
        if (isNaN(celkem) || celkem <= 20) {
            vystupKotouce.innerHTML = "Pouze samotná osa (20 kg) nebo zadej váhu nad 20 kg.";
            return;
        }

        let naStranu = (celkem - 20) / 2;
        const rozpis = [];

        for (const kotouc of dostupneKotouce) {
            const pocet = Math.floor(naStranu / kotouc);
            if (pocet > 0) {
                rozpis.push(`${pocet}× ${kotouc} kg`);
                naStranu = +(naStranu - pocet * kotouc).toFixed(2);
            }
        }

        const textKotoucu = rozpis.length > 0 ? rozpis.join(", ") : "jen osa";
        vystupKotouce.innerHTML = `Na každou stranu (${((celkem - 20) / 2).toFixed(2)} kg): <strong>${textKotoucu}</strong>`;
    }

    if (vstupVaha) {
        vstupVaha.addEventListener("input", spocitejKotouce);
        spocitejKotouce();
    }
});
