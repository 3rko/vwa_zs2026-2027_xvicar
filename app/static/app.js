document.addEventListener("DOMContentLoaded", () => {
    const displej = document.getElementById("mobil-displej");
    const obrCvik = document.getElementById("obrazovka-cvik");
    const obrPauza = document.getElementById("obrazovka-pauza");
    const btnPozastavit = document.getElementById("m-btn-pozastavit");
    const btnPreskocit = document.getElementById("m-btn-preskocit");

    const elMin = document.getElementById("m-min");
    const elSek = document.getElementById("m-sek");
    const minUp = document.getElementById("m-min-up");
    const minDown = document.getElementById("m-min-down");
    const sekUp = document.getElementById("m-sek-up");
    const sekDown = document.getElementById("m-sek-down");

    const vychoziSekundy = displej ? parseInt(displej.dataset.defaultSeconds || "90", 10) : 90;
    let zbyvaSekund = vychoziSekundy;
    let intervalId = null;

    function zobrazPauzu() {
        if (obrCvik) obrCvik.classList.add("skryto");
        if (obrPauza) obrPauza.classList.remove("skryto");
        if (btnPozastavit) btnPozastavit.classList.add("skryto");
        if (btnPreskocit) btnPreskocit.classList.remove("skryto");
    }

    function zobrazCvik() {
        if (intervalId !== null) {
            clearInterval(intervalId);
            intervalId = null;
        }
        if (obrPauza) obrPauza.classList.add("skryto");
        if (obrCvik) obrCvik.classList.remove("skryto");
        if (btnPreskocit) btnPreskocit.classList.add("skryto");
        if (btnPozastavit) btnPozastavit.classList.remove("skryto");
    }

    function vykresliCas() {
        const safe = Math.max(0, zbyvaSekund);
        const min = Math.floor(safe / 60);
        const sek = safe % 60;
        if (elMin) elMin.textContent = String(min).padStart(2, "0");
        if (elSek) elSek.textContent = String(sek).padStart(2, "0");
    }

    function spustOdpocet() {
        if (intervalId !== null) {
            clearInterval(intervalId);
            intervalId = null;
        }
        if (zbyvaSekund <= 0) {
            zbyvaSekund = vychoziSekundy;
        }
        zobrazPauzu();
        vykresliCas();

        intervalId = setInterval(() => {
            zbyvaSekund -= 1;
            vykresliCas();
            if (zbyvaSekund <= 0) {
                zbyvaSekund = 0;
                zobrazCvik();
            }
        }, 1000);
    }

    if (minUp) minUp.addEventListener("click", () => { zbyvaSekund += 60; vykresliCas(); });
    if (minDown) minDown.addEventListener("click", () => { zbyvaSekund = Math.max(0, zbyvaSekund - 60); vykresliCas(); });
    if (sekUp) sekUp.addEventListener("click", () => { zbyvaSekund += 15; vykresliCas(); });
    if (sekDown) sekDown.addEventListener("click", () => { zbyvaSekund = Math.max(0, zbyvaSekund - 15); vykresliCas(); });

    if (btnPreskocit) {
        btnPreskocit.addEventListener("click", () => {
            zbyvaSekund = 0;
            zobrazCvik();
        });
    }

    if (btnPozastavit) {
        btnPozastavit.addEventListener("click", () => {
            zbyvaSekund = vychoziSekundy;
            spustOdpocet();
        });
    }

    vykresliCas();
    if (displej && displej.dataset.autostart === "1") {
        spustOdpocet();
    }

    // Rozbalovací menu cviků
    const roletkaBtn = document.getElementById("mobil-roletka-btn");
    const roletkaMenu = document.getElementById("mobil-roletka-menu");
    if (roletkaBtn && roletkaMenu) {
        roletkaBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            const otevreno = !roletkaMenu.classList.contains("skryto");
            roletkaMenu.classList.toggle("skryto", otevreno);
            roletkaBtn.setAttribute("aria-expanded", String(!otevreno));
        });
        document.addEventListener("click", () => {
            roletkaMenu.classList.add("skryto");
            roletkaBtn.setAttribute("aria-expanded", "false");
        });
    }

    // Kalkulačka kotoučů na 20kg osu
    const kotouce = [25, 20, 15, 10, 5, 2.5, 1.25];

    function rozpisKotoucu(vahaCelkem) {
        const v = parseFloat(vahaCelkem);
        if (isNaN(v) || v <= 20) {
            return "Pouze samotná osa (20 kg)";
        }
        let naStranu = (v - 20) / 2;
        const casti = [];
        for (const k of kotouce) {
            const cnt = Math.floor(naStranu / k);
            if (cnt > 0) {
                casti.push(`${cnt}× ${k} kg`);
                naStranu = +(naStranu - cnt * k).toFixed(2);
            }
        }
        return casti.length > 0 ? `Kotouče na stranu: ${casti.join(", ")}` : "Pouze samotná osa (20 kg)";
    }

    const inputVaha = document.getElementById("m-vaha");
    const pruhKotouce = document.getElementById("mobil-kotouce");
    const textKotouce = document.getElementById("mobil-kotouce-text");

    function obnovKotouce() {
        if (!inputVaha || !pruhKotouce || !textKotouce) return;
        const maZatez = pruhKotouce.dataset.isWeighted === "1";
        const val = parseFloat(inputVaha.value);
        if (!maZatez || isNaN(val) || val <= 0) {
            pruhKotouce.classList.add("skryto");
            return;
        }
        pruhKotouce.classList.remove("skryto");
        textKotouce.textContent = rozpisKotoucu(val);
    }

    if (inputVaha) {
        inputVaha.addEventListener("input", obnovKotouce);
        obnovKotouce();
    }

    const pruhPauzaKotouce = document.getElementById("mobil-kotouce-pauza");
    const textPauzaKotouce = document.getElementById("mobil-kotouce-pauza-text");
    if (pruhPauzaKotouce && textPauzaKotouce) {
        textPauzaKotouce.textContent = rozpisKotoucu(pruhPauzaKotouce.dataset.vaha || "0");
    }

    // Krokovací tlačítka - / +
    document.querySelectorAll(".mobil-krok-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const cil = document.getElementById(btn.dataset.target);
            if (!cil) return;
            const delta = parseFloat(btn.dataset.delta || "1");
            const aktualni = parseFloat(cil.value) || 0;
            const dalsi = Math.max(0, +(aktualni + delta).toFixed(1));
            cil.value = btn.dataset.target === "m-opakovani" ? Math.round(dalsi) : dalsi;
            if (btn.dataset.target === "m-vaha") {
                obnovKotouce();
            }
        });
    });
});
