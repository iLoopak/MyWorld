# MyWorld · vizuální vzorkovnice

**Fiktivní české podhůří.** Ulice a domy mají lidské měřítko, v lese se střídají mýtiny a hustší porost. Ostrov nekončí zdí mlhy. Nové části mají působit, jako by sousedily s těmi hotovými, ale ne jako převlečené kopie. Tohle je vzorkovnice rozhodnutí, ne seznam všeho, co už existuje.

## 1. Co je vzor a co ještě není

| Vzorek | Stav | Co z něj přebírat |
|---|---|---|
| [Hostinec U Jelena](Nahledy/01-hostinec-studio.jpg) | **Schválený model.** Vývěsky byly potom doladěné a jsou v buildu. | Váha domu, hluboká ostění, římsa, skutečná střecha a okapy, členění parteru, několik drobných detailů. Zlaté patkové písmo je pro hostinec, ne pro celé město. |
| [Pekárna a drogerie](Nahledy/02-ulicni-sada-studio.jpg) | **Použité v playtestu.** | Společný materiálový jazyk, odlišná střecha, fasádní rytmus i vývěska. Pekárna má měkčí kreslený nápis s diakritikou; drogerie civilní bezpatkový. |
| [Obytný dům](Nahledy/03-obytny-dum-studio.jpg) | **Použitý v playtestu.** | Tichá obytná varianta bez vývěsky a komerční markýzy. Do nového bloku měnit i siluetu a rytmus oken, ne jen barvu. |
| [Ulice ve hře](Nahledy/04-ulice-unity.jpg) | **Měřítko a návaznost.** | Pohled z úrovně chodce, dlažba podél ulice, čitelný asfalt a obrubník. Prázdné prostranství a opakované domy jsou WIP, ne předloha k množení. |
| [Jízda lesem](Nahledy/05-les-plus-silnice-wip-unity.jpg) | **Pohyb a navazování ověřené; vzhled lesa WIP.** | Profil silnice, čitelné zatáčky a různá hloubka porostu. Blokové keře, kónické dálkové stromy a jednotvárný trávník nekopírovat jako cílovou kvalitu. |
| [Ostrov ve hře](Nahledy/06-silueta-ostrova-unity.jpg) | **Vzor pro formát světa a dohled, ne pro hustotu.** | V dálce má zůstat silueta krajiny a zástavby. Detail ubírat pomocí LOD, nezahazovat celé kopce. Moře přechází do horizontu bez viditelné hrany plochy. |

První tři náhledy jsou ze studia v Blenderu, další přímo z Unity. Scény [Podlesi.blend](../Podlesi.blend) a [MyWorldNature.blend](../MyWorldNature.blend) jsou editovatelné vzorníky, ne další levely. Detaily importu budov a licence jsou v [STREET-KIT.md](../STREET-KIT.md). Přesná měřítka a počty trojúhelníků jsou v [street-stats.json](../street-stats.json), ne v odhadu podle obrázku.

## 2. Pravidla pro další díly

- **Stavby:** nejdřív silueta a půdorys, pak hloubka ostění, střecha, okapy a vstup, nakonec rekvizity. Tlumená krémová a okrová omítka, pálená krytina, břidlice a dřevo. Pestrost hlavně v hmotě a funkci. Žádné skutečné značky ani jeden „univerzální starý font“.
- **Povrchy a průchodnost:** silnice má vlastní plynulý podélný profil i příčný průřez. Vizuální a kolizní povrch se nesmějí rozjet. Možný vstup musí mít souvislou dlažbu nebo cestu až k prahu, bez pásu trávy. Dlažba sleduje směr chůze a obruba má důvod. Co má zůstat ostré (schod, opěrná zeď), se nezahlazuje.
- **Terén a zeleň:** porost ve skupinách a vrstvách. Průhledy na trasu a orientační body mají přednost před hustotou. U blízkých listnáčů musí být z boku vidět jemné větve, mezery a menší skupiny listů. Koruna nesmí vypadat jako několik nafouknutých zelených balónů. Podle druhu měnit i tvar koruny a směr větví. V dálce stačí levný obrys bez nápadného mizení.
- **Vozidla:** současný hatchback je referencí pro měřítko a jízdní chování, ne pro kvalitu modelu. Pro první detailní náhradu kontrolovat oblé podběhy, křivky střechy a kapoty, odlesky skla, čitelné zadní lampy a kola přímo z herní kamery. Výměna modelu nemění ovládání ani jízdní fyziku.
- **Export:** Unity 6 URP, Blender, metry, pivot uprostřed půdorysu na zemi. U budov zachovat názvy slotů a UV0; sdílený atlas používat, pokud odpovídá materiálu. Kolize dělat jako jednoduchou funkční reprezentaci půdorysu. Nezvyšovat rozpočet shadery, materiály nebo detailem, který hráč z běžného pohledu neuvidí.

## 3. Jak přibývá nový vzorek

1. **Vyber nejbližší existující vzor.** Nová budova má konkrétní důvod lišit se třeba střechou, osazením do svahu nebo parterem. Neopakuj stejný obchod a nápis o tři dveře dál.
2. **Dej model vedle vzoru.** Jeden snímek ze stejného místa v Unity při běžné výšce kamery, u významných budov ještě detail vstupu. U terénu pošli i snímek z trasy nebo vyhlídky. Blender náhled potvrzuje model, ne chování ani vzhled ve hře.
3. **Zapiš krátkou kartu:** role, nejbližší vzor, půdorys a pivot, zdroj, materiály, rozpočet LOD a výsledek kontrol importu, kontaktu se zemí a kolize. Na začátku stav **WIP**. Do vzorů přesuň až po kontrole v Unity; za schválené označ jen to, co Lukáš skutečně odsouhlasil.

## 4. První doplnění návsi

- [Chodníky a vstupy](Nahledy/07-pristupy-unity.jpg), [radnice a náves](Nahledy/08-naves-unity.jpg). Předběžná obrazová reference z Unity: schody dosedají na dlažbu a vstup se dá dojít pěšky. V osmi přístupech prošla kontrola povrchu i chůze skutečným ovladačem. Samotné modely zatím označené „použité v playtestu“, nikoli schválené uživatelem.
- [Nové modely, půdorysy a export](../TOWN2-KIT.md) · [Vymezení a testy dlažby](../TOWN-PAVING.md). Zdroje v [PodlesiSquare.blend](../PodlesiSquare.blend). Starší záběr ulice ponechávám jako historii před dotažením dlažby, ne jako vzor zeleného pásu před vstupem.

## 5. Mobiliář návsi

[Náves s lucernou a posezením v Unity](Nahledy/09-mobiliar-naves-unity.jpg) je první prověřené osazení, ne pravidlo pro pravidelný rozestup lamp. Zachovat místo u průchodů, měnit tvar podle ulice a sdílet litinu i dřevo. [Městské detaily](../FURNITURE-KIT.md) popisují modely, půdorysy, kolize a dva názorné druhy lamp; v této verzi nesvítí.
