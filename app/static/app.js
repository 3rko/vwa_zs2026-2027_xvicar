document.addEventListener("DOMContentLoaded", () => {
    // 1. Odpočet pauzy (Rest Timer)
    const displej = document.getElementById("casovac-displej");
    const btnStart = document.getElementById("btn-start-timer");
    const btnReset = document.getElementById("btn-reset-timer");

    let zbyvaSekund = 90;
    let intervalId = null;

    function vykresliCas() {
        if (!displej) return;
        const minuty = Math.floor(zbyvaSekund / 60);
        const sekundy = zbyvaSekund % 60;
        const mm = String(minuty).padStart(2, "0");
        const ss = String(sekundy).padStart(2, "0");
        displej.textContent = `${mm}:${ss}`;
    }

    if (btnStart) {
        btnStart.addEventListener("click", () => {
            if (intervalId !== null) return;
            if (zbyvaSekund <= 0) zbyvaSekund = 90;
            intervalId = setInterval(() => {
                zbyvaSekund -= 1;
                vykresliCas();
                if (zbyvaSekund <= 0) {
                    clearInterval(intervalId);
                    intervalId = null;
                    displej.textContent = "00:00 – Pauza u konce!";
                }
            }, 1000);
        });
    }

    if (btnReset) {
        btnReset.addEventListener("click", () => {
            clearInterval(intervalId);
            intervalId = null;
            zbyvaSekund = 90;
            vykresliCas();
        });
    }

    // 2. Kalkulačka kotoučů na 20kg osu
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
