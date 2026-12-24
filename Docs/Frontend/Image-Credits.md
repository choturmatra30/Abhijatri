# Image credits

Every photograph the public app shows, with its licence. Platform Foundation 17 allows only team-owned, explicitly
licensed, open-licence (with attribution) or public-domain images; this file is the record for the open-licence ones.
Add a row here in the same change that adds an image, and never add an image without one.

**How the images are used.** Each photo was downloaded from Wikimedia Commons on 4 November 2026, resized to at most
1024 px wide and re-encoded as WebP (which also removes EXIF and GPS metadata), and is self-hosted under
`frontend/public/images/destinations/`, so the site never hotlinks. The app shows the author (linked to the source
page), the licence (linked) and "resized" on the photo wherever it appears (`components/common/ImageCredit.tsx`). The
data lives in `frontend/src/data/destinationImages.ts`.

**Share-alike.** These licences are CC BY-SA. The resized copies are shared under the same licence as their originals.

| Destination  | File (self-hosted)                      | Shows                                                       | Author               | Licence                                                         | Source                                                                                                             |
| ------------ | --------------------------------------- | ----------------------------------------------------------- | -------------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Cox's Bazar  | `coxs-bazar.webp` (1024 × 682, 22 KB)   | People on the beach at sunset                               | Tanweer Morshed      | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Cox's Bazar sea beach 01.jpg](https://commons.wikimedia.org/wiki/File:Cox%27s_Bazar_sea_beach_01.jpg)             |
| Sajek Valley | `sajek-valley.webp` (1024 × 683, 89 KB) | Clouds between the hills                                    | Sahriar ahmed tasvir | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Clouds at Sajek Valley 20171220.jpg](https://commons.wikimedia.org/wiki/File:Clouds_at_Sajek_Valley_20171220.jpg) |
| Sylhet       | `sylhet.webp` (1024 × 682, 179 KB)      | A boat in Ratargul Swamp Forest                             | Sumon Mallick        | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Ratargul Swamp Forest, Sylhet..jpg](https://commons.wikimedia.org/wiki/File:Ratargul_Swamp_Forest,_Sylhet..jpg)   |
| Sundarbans   | `sundarbans.webp` (1024 × 682, 161 KB)  | Mangrove forest along a river at Karamjal (Bangladesh side) | Shahid BDWiki        | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Karamjal Point, SUNDARBAN.jpg](https://commons.wikimedia.org/wiki/File:Karamjal_Point,_SUNDARBAN.jpg)             |
| Bandarban    | `bandarban.webp` (1024 × 576, 58 KB)    | Hill ranges seen from Nilgiri                               | Tanvir Rahat         | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Nilgiri, Bandarban, Bangladesh.jpg](https://commons.wikimedia.org/wiki/File:Nilgiri,_Bandarban,_Bangladesh.jpg)   |

Licence and author were read from each file's Commons metadata (`extmetadata`), not assumed. Candidates rejected:
several Sundarbans photos from West Bengal, India (wrong country for these guides), and a Kotka photo that showed open
grassland rather than the mangrove.

## Places to see (added 1 December 2026)

One photo per place in the "Places to see" slideshow of each destination page. Each was downloaded from Wikimedia
Commons on 1 December 2026 (the 1280 px thumbnail), resized to 640 px wide and re-encoded as WebP with all metadata
removed (no EXIF or GPS), and is self-hosted under `frontend/public/images/places/`. The data lives in
`frontend/src/data/placeImages.ts`; the destination page lists every credit (author linked to the source, licence
linked, "resized") under **Photo credits**. Licence and author were read from each file's Commons metadata
(`extmetadata`). The photos are cached for offline use when shown and when their destination is saved as an offline pack
(Decisions 2026-12-01). The resized copies of CC BY-SA photos are shared under the same licence; the CC0 photo needs no
credit but is credited anyway.

| Place                  | File (self-hosted)                       | Author                                       | Licence                                                         | Source                                                                                                                                                                             |
| ---------------------- | ---------------------------------------- | -------------------------------------------- | --------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Nilachal               | `nilachal.webp` (640 × 426, 18 KB)       | Moheen Reeyad                                | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Nilachal, Bandarban (2Q7A0635).jpg](<https://commons.wikimedia.org/wiki/File:Nilachal,_Bandarban_(2Q7A0635).jpg>)                                                                 |
| Nilgiri                | `nilgiri.webp` (640 × 360, 39 KB)        | Tanvir Rahat                                 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Nilgiri, Bandarban, Bangladesh 3.jpg](https://commons.wikimedia.org/wiki/File:Nilgiri,_Bandarban,_Bangladesh_3.jpg)                                                               |
| Boga Lake              | `boga-lake.webp` (640 × 480, 67 KB)      | Masum Ibn Musa                               | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Boga Lake at Bandarban, Bangladesh.JPG](https://commons.wikimedia.org/wiki/File:Boga_Lake_at_Bandarban,_Bangladesh.JPG)                                                           |
| Keokradong             | `keokradong.webp` (640 × 360, 52 KB)     | Shamim2838                                   | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Keokradong, Ruma, Bandarban, Bangladesh.jpg](https://commons.wikimedia.org/wiki/File:Keokradong,_Ruma,_Bandarban,_Bangladesh.jpg)                                                 |
| Nafakhum Falls         | `nafakhum-falls.webp` (640 × 470, 25 KB) | Asikul Islam Himel                           | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Nafakhum falls.jpg](https://commons.wikimedia.org/wiki/File:Nafakhum_falls.jpg)                                                                                                   |
| Laboni beach           | `laboni-beach.webp` (640 × 480, 33 KB)   | কুউ পুলক                                       | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Evening sports, Laboni beach.jpg](https://commons.wikimedia.org/wiki/File:Evening_sports,_Laboni_beach.jpg)                                                                       |
| Sugandha beach         | `sugandha-beach.webp` (640 × 360, 13 KB) | Munshimiyan                                  | [CC0](https://creativecommons.org/publicdomain/zero/1.0/)       | [Sugandha Beach, Cox's Bazar.jpg](https://commons.wikimedia.org/wiki/File:Sugandha_Beach,_Cox%27s_Bazar.jpg)                                                                       |
| Kolatoli beach         | `kolatoli-beach.webp` (640 × 424, 10 KB) | Thomas Faraday                               | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Kolatoli, Cox's Bazar Sea Beach.jpg](https://commons.wikimedia.org/wiki/File:Kolatoli,_Cox%27s_Bazar_Sea_Beach.jpg)                                                               |
| Marine Drive           | `marine-drive.webp` (640 × 480, 44 KB)   | Rocky Masum                                  | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Marine drive, Cox's Bazar.jpg](https://commons.wikimedia.org/wiki/File:Marine_drive,_Cox%27s_Bazar.jpg)                                                                           |
| Himchari National Park | `himchari.webp` (640 × 426, 61 KB)       | Moheen Reeyad                                | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Himchari Waterfall (01).jpg](<https://commons.wikimedia.org/wiki/File:Himchari_Waterfall_(01).jpg>)                                                                               |
| Inani beach            | `inani-beach.webp` (640 × 426, 25 KB)    | Arjit Chowdhury                              | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Inani Beach in the day (21 February 2014).jpg](<https://commons.wikimedia.org/wiki/File:Inani_Beach_in_the_day_(21_February_2014).jpg>)                                           |
| Seafood                | `seafood.webp` (640 × 480, 42 KB)        | আদিল                                         | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Fish market.JPG](https://commons.wikimedia.org/wiki/File:Fish_market.JPG)                                                                                                         |
| Ruilui Para            | `ruilui-para.webp` (640 × 426, 21 KB)    | Anica Tabassum                               | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Sajek Valley, Rangamati,Bangladesh.jpg](https://commons.wikimedia.org/wiki/File:Sajek_Valley,_Rangamati,Bangladesh.jpg)                                                           |
| Konglak Para           | `konglak-para.webp` (640 × 480, 69 KB)   | Rezuan Chowdhury                             | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Konglak para, Sajek.jpg](https://commons.wikimedia.org/wiki/File:Konglak_para,_Sajek.jpg)                                                                                         |
| Karamjal               | `karamjal.webp` (640 × 426, 34 KB)       | Umme Saimum                                  | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Before Sunset - Karamjal at Sundarbans.png](https://commons.wikimedia.org/wiki/File:Before_Sunset_-_Karamjal_at_Sundarbans.png)                                                   |
| Kotka                  | `kotka.webp` (640 × 480, 23 KB)          | Zeesan R Chowdhury                           | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Morning at Kotka, Sundarbans.JPG](https://commons.wikimedia.org/wiki/File:Morning_at_Kotka,_Sundarbans.JPG)                                                                       |
| Kochikhali             | `kochikhali.webp` (640 × 480, 77 KB)     | মঈনুল                                         | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [Sun Set in Sundarbans.jpg](https://commons.wikimedia.org/wiki/File:Sun_Set_in_Sundarbans.jpg)                                                                                     |
| Hiron Point            | `hiron-point.webp` (640 × 480, 15 KB)    | MD AMANAT ULLAH                              | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Excoecharia forest with sand dunes at Hiron Point in Sundarbans.jpg](https://commons.wikimedia.org/wiki/File:Excoecharia_forest_with_sand_dunes_at_Hiron_Point_in_Sundarbans.jpg) |
| Ratargul Swamp Forest  | `ratargul.webp` (640 × 454, 95 KB)       | Abdulmominbd                                 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Ratargul 0276.jpg](https://commons.wikimedia.org/wiki/File:Ratargul_0276.jpg)                                                                                                     |
| Jaflong                | `jaflong.webp` (640 × 360, 78 KB)        | Rocky Masum                                  | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Tea Garden of Jaflong.jpg](https://commons.wikimedia.org/wiki/File:Tea_Garden_of_Jaflong.jpg)                                                                                     |
| Shatkora curry         | `shatkora.webp` (640 × 302, 13 KB)       | Akhtar Owais Ahmed / Flickr user: bandashing | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)       | [ꠢꠣꠔꠇꠠꠣ.jpg](https://commons.wikimedia.org/wiki/File:%EA%A0%A2%EA%A0%A3%EA%A0%94%EA%A0%87%EA%A0%A0%EA%A0%A3.jpg)                                                                   |

Candidates rejected: photos already used as a destination heading (Nilgiri, Karamjal and Ratargul each got a different
photo), portrait photos that crop badly in a landscape slide, and a dried-fish photo for "Seafood" (the fish market fits
better).

## Place pages (added 24 December 2026, #266)

The place pages of Cox's Bazar and Sylhet use the photos above and five more from Wikimedia Commons, downloaded on
24 December 2026 and prepared the same way (640 px wide, WebP, no metadata). Their data, with the credit, licence and
source, lives in `backend/scripts/place_seed_content.py`; the place page shows the credit under the photo. The loader
refuses a photo without an open licence.

| Place | File (self-hosted) | Author | Licence | Source |
| --- | --- | --- | --- | --- |
| Lalakhal | `lalakhal.webp` (640 × 360, 24 KB) | Sadiakorobi | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Lalakhal Sylhet.jpg](<https://commons.wikimedia.org/wiki/File:Lalakhal_Sylhet.jpg>) |
| Sada Pathor, Bholaganj | `sada-pathor.webp` (640 × 427, 49 KB) | Rahirafsan | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Bholaganj Sada Pathor.jpg](<https://commons.wikimedia.org/wiki/File:Bholaganj_Sada_Pathor.jpg>) |
| Shah Jalal Dargah | `shah-jalal-dargah.webp` (640 × 480, 40 KB) | এ.এস পার্থ | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Shahjalal mazar gate.jpg](<https://commons.wikimedia.org/wiki/File:Shahjalal_mazar_gate.jpg>) |
| Keane Bridge | `keane-bridge.webp` (640 × 480, 46 KB) | CAPTAIN RAJU | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Keane Bridge (Sylhet) in 2021.04.jpg](<https://commons.wikimedia.org/wiki/File:Keane_Bridge_(Sylhet)_in_2021.04.jpg>) |
| Khadimnagar National Park | `khadimnagar.webp` (640 × 360, 94 KB) | Rocky Masum | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [Khadimnagar National Park 02.jpg](<https://commons.wikimedia.org/wiki/File:Khadimnagar_National_Park_02.jpg>) |
