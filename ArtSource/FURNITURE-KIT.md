# Podlesí – mobiliář pro jeden dokončený blok

**Import a rozmístění ověřené v Unity.** Nejbližší živý vzor: [08-naves-unity](Vzorkovnice/Nahledy/08-naves-unity.jpg), pumpa a přilehlá světlá dlažba. Doplňujeme okraj návsi a pekárnu, ne střed zbytečnými předměty. Tvar staré litiny a tón dřeva navazují na pumpu a hostinec. Obě lampy mají jinou funkci i siluetu; zadní opěrka a loketní zakončení patří k místu pro delší posezení u pumpy, nízká lavička k otevřenému okraji náměstí. Koš má skutečnou vložku, stříšku a čitelný otvor. Bez skutečných značek.

## Rozměry a materiály

| FBX | Šířka × hloubka × výška | Tris | Smysluplná místa |
|---|---:|---:|---|
| LampaNavsi | .546 × .546 × 4.291 m | 1 920 / LOD1 610 | Široká plocha, čtvercová skleněná lucerna |
| LampaUlice | .563 × 1.103 × 3.932 m | 1 596 / LOD1 480 | Úzký chodník, průměr patky .336 m, vyšší přesah směrem k silnici |
| Lavicka | 1.944 × .565 × .882 m | 2 388 | Okraj návsi, dřevěné latě na litině, opěrka a skutečné kovové kotvy |
| LavickaBez | 1.711 × .548 × .496 m | 904 | Nízký neokázalý sedák, kámen pod ocelí; sedá se z obou stran |
| Kos | .443 × .448 × .946 m | 3 224 | Těsně vedle posezení nebo mimo osu vstupu u pekárny |

Jedna síť na model, pivot na zemi, Unity lokálně +Y je nahoru a −Z směřuje k ulici; FBX stejné nastavení jako domy. Ocel, kresba dřeva, patina a pískovec používají **shodný** `MW_Architecture` a původní atlas. Matná plocha smoothness .20–.27, metal 0 (druhý materiál kvůli oceli není nutný). Čočky lamp jsou neprůhledný `MW_ArchGlass` se stejnou UV0 texturou, bez render lights. Případná noční svítivost nesmí změnit společný materiál skel budov, použít jen vlastní instanci pro svítidla. Doporučené sockety pro pozdější světlo: `LampaNavsi (0,3.688,0)`, `LampaUlice (0,3.682,−.654)`, směr (0,−1,0) ve světlech úměrně úzkých pro tento úsek. První checkpoint lampy nerozsvěcuje.

Použij kvádrové proxy z `physical` v [furniture-stats.json](furniture-stats.json); světlo a lampové patky vůči půdorysu, nízký sedák a jeho vyšší opěrka zvlášť. Pro dvě převlékané LOD sítě bez rozdílného pivotu a krytu stačí volitelný LODGroup, první přechod při projekční výšce přibližně .035–.045 z výšky obrazovky. Lavičky a koše zatím bez LOD1, jde dohromady o několik kusů.

## Sedm návrhů umístění

Světový X/Y/Z v metrech, výška 0, Unity yaw kolem +Y. Pumpu nech na (−25,0,17), neumisťuj lampy ani koše automaticky do všech rohů.

- `Lavicka` (−28.10,0,19.65), yaw 0; `Kos` (−29.80,0,19.57), yaw 0; společně vidí na pumpu.
- `LampaNavsi` (−31.95,0,21.10), yaw 13, a (−14.10,0,4.35), yaw −30. Lemují náměstí, ne radniční přístup.
- `LavickaBez` (−24.10,0,2.00), yaw 180; jižní hrana.
- `LampaUlice` (−3.965,0,−13.25), yaw −90; `Kos` (−6.70,0,−4.60), yaw −90. Koš je v rozšířené části dlažby u pekárny, lampa dál od dveří s podchozím ramenem.

Z geometrie a navržených boxů ve výšce do 2.12 m: **4 170** vzorků na opravdu dlážděných plochách z revize `460d5c1`; 8 vchodů mimo zásah, nejbližší odstup od ochranného pásma dveří 2.151 m. U patky uliční lampy zůstává **1.667 m** souvislé šířky k okraji chodníku, i když je spodek lampy modelovaný; nejbližší odstup k okraji vozovky se stávajícím obrubníkem 0.217 m. Přehrávač prošel `-worldProof` s mobiliářem i bez něj: 942 kontrol kolize dlažby a skutečný průchod ke všem osmi dveřím bez chyb.

## Zdroj a ověření

`MestskeDetaily.blend` je editovatelná scéna originálních modelů s přibaleným atlasem. Exporty mají původní modul bez dlažby, stávajících domů a světel. Studiové a srovnávací náhledy jsou **z Blenderu** (projektové budovy z připnutého commitu, známé souřadnice kamer, studiové pozadí a materiálová zástupka dlažby). Nejsou z Unity.

    B="$HOME/Applications/Blender.app/Contents/MacOS/Blender"
    "$B" -b --factory-startup --python-exit-code 1 -P make_furniture.py -P check_furniture.py -- preview stage
    python3 check_layout.py

Je-li potřeba, nastav `MYWORLD_ATLAS` na původní PNG a `MYWORLD_PROJECT` na checkout s commitem `460d5c1`. Náhledy přepínačů `preview` a `stage` jsou volitelné. Kontroly nemění původní repozitář.
