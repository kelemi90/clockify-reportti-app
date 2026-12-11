# Clockify-tiimiraportti

Sovellus hakee Clockifysta jokaisen tiimiläisen käyttämän ajan ja tekee siitä PDF-raportin. Raportin voi rajata projektiin ja ajanjaksoon, ja tallennuskansion voi valita itse.

## Vaatimukset

- Windows
- [Python 3](https://www.python.org/downloads/) (vain sovelluksen rakentamiseen; asennuksessa ruksi kohtaan *Add Python to PATH*)
- Clockify-tili ja oma API-avain (ks. [API haku](#api-haku))
- Koko tiimin tuntien raportointi vaatii Admin-oikeudet Clockify-työtilassa. Ilman niitä raportti sisältää vain omat tunnit.

## Asennus

Jos käytetään valmista asennuspakettia, kaksoisklikkaa `ClockifyRaportti-Setup.exe` ja seuraa ohjatun asennuksen vaiheita.

Valinnainen komentoriviltä rakennus:

1. Asenna Python 3 ja Inno Setup 6.
2. Kaksoisklikkaa `build_exe.bat`.
3. Jos Defender kysyy lupaa, salli se.

Tämä luo sovelluksen kansioon `dist\ClockifyRaportti` ja asennuspaketin tiedostoon `dist\ClockifyRaportti-Setup.exe`.

### macOS-rakennus

Macilla aja terminaalissa projektikansion juuresta:

```sh
chmod +x build_macos.sh
./build_macos.sh
```

Rakennus vaatii Python 3:n ja Xcode Command Line Tools:in. Komento luo asennuspaketin
`dist/ClockifyRaportti-1.0.0.dmg`. Kaksoisklikkaa DMG-tiedostoa ja vedä
`ClockifyRaportti.app` Kansioihin.

### Käyttö

`dist`-kansiossa löytyy `ClockifyRaportti.exe`, joka on itse sovellus. Kaksoisnapsauttamalla käynnistät sovelluksen.

Sovellus kysyy alussa API-avainta. Katso [API haku](#api-haku). Avain tallennetaan käyttäjäkohtaiseen asetuskansioon, joten sitä ei tarvitse syöttää uudelleen. Kun olet lisännyt API-avaimen, pääset valitsemaan:

1. työtilan (jos niitä on useita)
2. projektin tai "Kaikki projektit"
3. ajanjakson: edellinen kuukausi, tämä kuukausi, viimeiset 30 päivää, koko projektin aika tai oma aikaväli
4. raportin muodon: yksi yhteinen PDF koko ryhmälle tai oma PDF jokaiselle henkilölle
5. kansion, johon PDF-raportit tallennetaan

Liikut valikossa nuolinäppäimillä ja Enterillä hyväksyt valinnan. Pitkässä projektilistassa voit suodattaa kirjoittamalla.
Henkilökohtaiset raportit tallennetaan samaan kansioon, ja tiedostonimessä on henkilön nimi.

## API haku

1. Avaa [Clockifyn API-avainten hallinta](https://app.clockify.me/manage-api-keys) ja kirjaudu sisään.
2. Luo tai kopioi API-avain.
3. Säilytä avain turvallisesti. Sovellus tallentaa sen omalle tietokoneellesi ensimmäisellä käyttökerralla.

## Rajoitukset

- Clockifyn Free-tilauksessa raportin aikaväli on enintään 31 päivää kerrallaan. Sovellus hakee siksi pidemmät ajanjaksot kuukausi kerrallaan ja yhdistää tulokset yhteen PDF:ään, joten pitkä haku voi kestää.
- "Koko projektin aika" hakee kuukausia taaksepäin, kunnes tulee kuusi tyhjää kuukautta peräkkäin. Jos projektissa on pidempi tauko, käytä omaa aikaväliä.
- Clockify voi rajoittaa API-pyyntöjen määrää tilauksesta riippuen. Sovellus odottaa ja yrittää uudelleen, jos raja tulee vastaan.

## Vianmääritys

| Ongelma | Ratkaisu |
|---|---|
| Virhe 401 | API-avain on väärä. Poista `.env`-tiedosto ja anna avain uudelleen. |
| Virhe 403 | Ei oikeuksia. Koko tiimin raportti vaatii Admin-oikeudet. |
| Virhe 400 | Tilaus ei salli valittua raporttia. Lyhennä ajanjaksoa tai tarkista tilaus. |
| Projekti ei näy listassa | Projekti voi olla toisessa työtilassa. Valitse oikea työtila alussa. Yksityinen tai arkistoitu projekti ei välttämättä näy. |
| Sovellus kaatuu | Virheteksti tallentuu `virhe.log`-tiedostoon sovelluksen kansioon. |

## Tiedostot

| Tiedosto | Kuvaus |
|---|---|
| `clockify_app.py` | Sovellus, jossa valinnat tehdään valikoista |
| `clockify_raportti.py` | Clockify-haku ja PDF-raportin muodostus (toimii myös komentoriviltä) |
| `build_exe.bat` | Rakentaa sovelluksen ja asennuspaketin |
| `requirements.txt` | Tarvittavat Python-paketit |
| `ClockifyRaportti.spec` | PyInstallerin rakennusasetukset |
| `ClockifyRaportti.iss` | Inno Setup -asennuspaketin asetukset |

`.env` sisältää API-avaimen, eikä sitä saa lisätä Gitiin. `.gitignore` estää sen oletuksena.
Asennetussa sovelluksessa avain tallennetaan käyttäjäkohtaisesti `%LOCALAPPDATA%\ClockifyRaportti\.env`-tiedostoon.
macOS-asennuksen avain tallennetaan `~/Library/Application Support/ClockifyRaportti/.env`-tiedostoon.