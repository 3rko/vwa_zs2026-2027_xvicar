document.addEventListener("DOMContentLoaded", () => {
    // 1. Rozbalování formuláře pro vytvoření nové šablony na stránce /templates
    const btnRozbalitSablonu = document.getElementById("btn-rozbalit-sablonu");
    const btnZavritSablonu = document.getElementById("btn-zavrit-sablonu");
    const sekceNovaSablona = document.getElementById("sekce-nova-sablona");

    if (btnRozbalitSablonu && sekceNovaSablona) {
        btnRozbalitSablonu.addEventListener("click", () => {
            const jeSkryto = sekceNovaSablona.classList.contains("skryto");
            sekceNovaSablona.classList.toggle("skryto", !jeSkryto);
            btnRozbalitSablonu.setAttribute("aria-expanded", String(jeSkryto));
            if (jeSkryto) {
                const prvniInput = sekceNovaSablona.querySelector("input");
                if (prvniInput) prvniInput.focus();
            }
        });
    }

    if (btnZavritSablonu && sekceNovaSablona) {
        btnZavritSablonu.addEventListener("click", () => {
            sekceNovaSablona.classList.add("skryto");
            if (btnRozbalitSablonu) {
                btnRozbalitSablonu.setAttribute("aria-expanded", "false");
            }
        });
    }

    // 1b. Modální okno pro plně rozbalený detail cviků v šabloně
    function zavriVsechnaModaly() {
        document.querySelectorAll(".sablona-modal-pozadi").forEach((m) => {
            m.classList.add("skryto");
        });
    }

    document.querySelectorAll("[data-modal-target]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const modalId = btn.dataset.modalTarget;
            const modal = modalId ? document.getElementById(modalId) : null;
            if (!modal) return;
            zavriVsechnaModaly();
            modal.classList.remove("skryto");
        });
    });

    document.querySelectorAll(".sablona-modal-zavrit, .sablona-modal-zavrit-btn").forEach((btn) => {
        btn.addEventListener("click", zavriVsechnaModaly);
    });

    document.querySelectorAll(".sablona-modal-pozadi").forEach((pozadi) => {
        pozadi.addEventListener("click", (e) => {
            if (e.target === pozadi) {
                zavriVsechnaModaly();
            }
        });
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            zavriVsechnaModaly();
        }
    });

    // 2. Aktivní trénink – telefonní displej a odpočet pauzy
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
    if (sekUp) sekUp.addEventListener("click", () => { zbyvaSekund += 5; vykresliCas(); });
    if (sekDown) sekDown.addEventListener("click", () => { zbyvaSekund = Math.max(0, zbyvaSekund - 5); vykresliCas(); });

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

    // 3. Rozbalovací menu cviků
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

    // 4. Kalkulačka kotoučů na 20kg osu a motivace u cviků bez osy
    const kotouce = [25, 20, 15, 10, 5, 2.5, 1.25];
    const motivacniHlasky = [
        "Každé čisté opakování tě posouvá dál – jedeme!",
        "Soustřeď se na kontrolu pohybu, síla přijde sama.",
        "Dneska to tam necháš – poctivá série se vždycky vrátí.",
        "Krok za krokem buduješ návyk i sílu."
    ];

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

    function textMotivace(val, minulaRaw) {
        if (minulaRaw && minulaRaw !== "") {
            const minula = parseFloat(minulaRaw);
            if (!isNaN(minula)) {
                const rozdil = +(val - minula).toFixed(1);
                if (rozdil > 0) {
                    return `O +${rozdil} kg víc než minule – skvělý progres!`;
                }
                if (rozdil === 0) {
                    return "Stejná zátěž jako minule – zkus přidat opakování!";
                }
            }
        }
        const index = Math.abs(Math.round(val)) % motivacniHlasky.length;
        return motivacniHlasky[index];
    }

    const inputVaha = document.getElementById("m-vaha");
    const pruhKotouce = document.getElementById("mobil-kotouce");
    const textKotouce = document.getElementById("mobil-kotouce-text");

    function obnovKotouce() {
        if (!inputVaha || !pruhKotouce || !textKotouce) return;
        const typNacini = pruhKotouce.dataset.equipmentType || "barbell";
        const val = parseFloat(inputVaha.value) || 0;

        if (typNacini === "barbell") {
            if (val <= 20) {
                pruhKotouce.classList.add("skryto");
                return;
            }
            pruhKotouce.classList.remove("skryto");
            textKotouce.textContent = rozpisKotoucu(val);
            return;
        }

        pruhKotouce.classList.remove("skryto");
        textKotouce.textContent = textMotivace(val, pruhKotouce.dataset.lastWeight || "");
    }

    if (inputVaha) {
        inputVaha.addEventListener("input", obnovKotouce);
        obnovKotouce();
    }

    const pruhPauzaKotouce = document.getElementById("mobil-kotouce-pauza");
    const textPauzaKotouce = document.getElementById("mobil-kotouce-pauza-text");
    if (pruhPauzaKotouce && textPauzaKotouce) {
        const typPauza = pruhPauzaKotouce.dataset.equipmentType || "barbell";
        const vahaPauza = parseFloat(pruhPauzaKotouce.dataset.vaha || "0") || 0;
        if (typPauza === "barbell") {
            if (vahaPauza <= 20) {
                pruhPauzaKotouce.classList.add("skryto");
            } else {
                pruhPauzaKotouce.classList.remove("skryto");
                textPauzaKotouce.textContent = rozpisKotoucu(vahaPauza);
            }
        } else {
            pruhPauzaKotouce.classList.remove("skryto");
            textPauzaKotouce.textContent = textMotivace(vahaPauza, "");
        }
    }

    // 5. Krokovací tlačítka - / +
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

    // 1c. Kopírování kódu přítele do schránky na stránce /friends
    const btnKopirovatKod = document.getElementById("btn-kopirovat-kod");
    const priateleKopieStav = document.getElementById("priatele-kopie-stav");
    if (btnKopirovatKod) {
        btnKopirovatKod.addEventListener("click", async () => {
            const kod = btnKopirovatKod.dataset.code || "";
            if (!kod) return;
            try {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    await navigator.clipboard.writeText(kod);
                }
            } catch (_) {
                // Fallback pro starší kontexty
            }
            if (priateleKopieStav) {
                priateleKopieStav.classList.remove("skryto");
                setTimeout(() => {
                    priateleKopieStav.classList.add("skryto");
                }, 2200);
            }
        });
    }

        // 1d. Interaktivní pilulky dnů v týdnu na stránce /profile
    document.querySelectorAll(".profil-den-checkbox").forEach((chk) => {
        chk.addEventListener("change", () => {
            const pilulka = chk.closest(".profil-den-pilulka");
            if (pilulka) {
                pilulka.classList.toggle("je-zvolen", chk.checked);
            }
        });
    });
