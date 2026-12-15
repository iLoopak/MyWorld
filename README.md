# MyWorld · první okruh

Fiktivní české podhůří. Městečko, most přes potok, dvě dlouhé zatáčky k vyhlídce a kratší pěší cesta zpět. Žádné převzaté mapy ani projekt Zlín.

## Spuštění

Unity 6000.3.29f1, URP 17.3.0. Otevři tuto složku jako projekt; scéna je `Assets/Scenes/MyWorld.unity`. Případně `./build-mac.command` a pak `open -n Build/MyWorld.app`. Neotvírej současně tutéž kopii projektu v editoru a v batch režimu.

WASD chůze/jízda; pohyb myši nebo šipky pro kameru; E nastoupit/vystoupit; R návrat na start; Shift běh; mezerník brzda. Pro vzdálenou myš `open -n Build/MyWorld.app --args -remoteMouse`.

## Co tento build ověřuje

Cílem je souvislá jízda a chůze, ne velikost mapy. Plynulý profil silnice je zdroj vykreslené i kolizní sítě; terén navazuje na silnici, ne naopak. Jedno odpoledne a jedna krátká trasa. Bez příběhu, závodů, provozu, inventáře či bodů.

Herní důkaz lze spustit přímo z binárky `Build/MyWorld.app/Contents/MacOS/MyWorld -batchmode -worldProof -logFile ./world-proof.log`. Výstupy jdou do `Build/Captures`; exit code odlišuje průchod a chybu, ne nahrazuje živý playtest.
