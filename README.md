# Clockify-tiimiraportti

Sovellus hakee Clockifysta jokaisen tiimiläisen käyttämän ajan ja tekee siitä PDF-raportin. Raportin voi rajata projektiin ja ajanjaksoon, ja tallennuskansion voi valita itse.

## Vaatimukset

- Windows
- [Python 3](https://www.python.org/downloads/) (vain sovelluksen rakentamiseen; asennuksessa ruksi kohtaan *Add Python to PATH*)
- Clockify-tili ja oma API-avain (ks. [API haku](#api-haku))
- Koko tiimin tuntien raportointi vaatii Admin-oikeudet Clockify-työtilassa. Ilman niitä raportti sisältää vain omat tunnit.

## Asennus

Kaksoisklikkaa `build_exe.bat`. Jos Defender kysyy lupaa, salli se. Tämä luo sovelluksen.

### Käyttö

`dist`-kansiossa löytyy `ClockifyRaportti.exe`, joka on itse sovellus. Kaksoisnapsauttamalla käynnistät sovelluksen.

Sovellus kysyy alussa API-avainta. Katso [API haku](#api-haku). Avain tallennetaan `.env`-tiedostoon sovelluksen viereen, joten sitä ei tarvitse syöttää uudelleen. Kun olet lisännyt API-avaimen, pääset valitsemaan:

1. työtilan (jos niitä on useita)
2. projektin tai "Kaikki projektit"
3. ajanjakson: edellinen kuukausi, tämä kuukausi, viimeiset 30 päivää, koko projektin aika tai oma aikaväli
4. kansion, johon PDF-raportti tallennetaan

Liikut valikossa nuolinäppäimillä ja Enterillä hyväksyt valinnan. Pitkässä projektilistassa voit suodattaa kirjoittamalla.

## API haku

1. Kirjaudu Clockifyyn ja avaa <https://app.clockify.me/user/preferences#advanced>
(tai valitse oikeasta yläkulmasta **Oma profiili**).
2. Valitse **Preferences**.
3. Valitse **Advanced**.
4. Mene kohtaan **API** ja paina **Manage API**.
5. Luo uusi API-avain. Voit nimetä sen niin, että se liittyy tähän projektiin.
6. Kopioi avain ja tallenna se talteen heti, sillä et saa samaa avainta enää uudelleen.

Luo täällä uusi API-avain, voit nimetä sen niin että se liittyy tähän projektiin.
Kun saat API-avaimen, kirjoita se ylös talteen, sillä et saa enää samaa avainta uudelleen.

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
| `build_exe.bat` | Rakentaa `ClockifyRaportti.exe`-tiedoston |
| `requirements.txt` | Tarvittavat Python-paketit |
| `ClockifyRaportti.spec` | PyInstallerin rakennusasetukset |

`.env` sisältää API-avaimen, eikä sitä saa lisätä Gitiin. `.gitignore` estää sen oletuksena.