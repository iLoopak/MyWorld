# Podlesí – radnice, nárožní dům, pumpa

Stav k předání: **WIP, ověřený Blender export a náhledy**. Řeší tři mezery ve stejné čtvrti, ne rozšíření mapy. Při převzetí zkontrolovat stejné záběry z výšky chodce přímo v Unity.

| Model | Úloha a nejbližší vzor | Půdorys / výška | Rozpočet |
|---|---|---:|---:|
| Radnice | Čitelný západní okraj návsi. Hloubka portálu vychází z hostince, přitom jiné okenní oblouky, světlý kámen, radniční hodiny a měděná zvonička. | 16 × 10 m / 16.38 m | 16 537 tris, 2 materiály |
| RohovyDum | Klidnější obytná strana. Od Dum se liší dvěma plnými podlažími, zkoseným nárožím s arkýřem a zapuštěnými dveřmi mimo osu. Bez nápisu a výlohy. | 10 × 9 m / 10.02 m | 7 814 tris, 2 materiály |
| Studna | Malá litinová pumpa s kamennou jímkou mimo hlavní směr chůze. | přibližně Ø 1.72 m / 1.66 m | 2 328 tris, 1 používaný materiál |

Původní návrhy a geometrie. Bez skutečných značek nebo převzatých emblémů. Použit stávající atlas MW_Architecture.png a UV0; žádná nová textura v Unity ani přidaný shader. Každý FBX je jeden mesh. Při vzdáleném dohledu má smysl zachovat siluetu střechy a věže, jemné nápisy a okenní reliéf zrušit až v pozdějším samostatném LOD; tady není LOD1 součást exportu.

Pivots uprostřed půdorysu na zemi, Unity osa Y nahoru, fasáda kouká do −Z. Souřadnice v metrech, vektory X/Y/Z níže jsou lokální. Přesná data jsou v [town2-stats.json](town2-stats.json), včetně obrysu odříznutého rohu domu.

| Vstup | Začátek schodu u dlažby | Pohledový cíl | Šířka na zemi |
|---|---|---|---:|
| Radnice jediný vstup | (0, 0.030, −5.660) | (0, 0.223, −4.58) | 2.80 m |
| Rohový dům jediný vstup | (−2.65, 0.030, −5.160) | (−2.65, 0.191, −4.30) | 1.651 m |

Stupně jsou skutečné a odpovídají výškám v metadatech. Dům a radnice mají skutečný výřez v hmotě u vstupu; nelepit na ně jeden kolizní box přes celou šířku, jinak se hráč nedostane až ke dveřím. Schody potřebují vlastní nízké kolizní proxy shodné s modelem. Kolem pumpy stačí kolize jejího těla a podle umístění i nízká nádržka; dlažba pod pumpou je mělká okrouhlá deska. Dveře jsou pouze exteriéry, žádný vstup dovnitř. Studiová zem a světla nejsou v modelových exportech.

**Reprodukce v Blenderu 4.5:**

    B="$HOME/Applications/Blender.app/Contents/MacOS/Blender"
    "$B" -b --factory-startup --python-exit-code 1 -P make_town2.py -P check_town2.py -- preview

Spouštět z ArtSource nad projektem nebo nastavit MYWORLD_ATLAS na původní atlas. Vlastní exporty, .blend a náhledy vzniknou vedle skriptu. Bez `-- preview` se render nepouští. Zdrojová scéna `PodlesiSquare.blend` již má atlas zabalený. Exteriéry při znovuimportování FBX prošly kontrolou rozměrů (1 mm tolerance), materiálů, UV, počtu ploch a nulových ploch, resp. 60 kontaktními a průchodovými sondami pro každý vstup. Nenahrazuje ověření povrchů a kolizí v Unity.
