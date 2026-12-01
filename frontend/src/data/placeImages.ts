import type { DestinationImage } from './destinationImages';

/**
 * Licensed photos for the "Places to see" slides (Decisions 2026-12-01).
 *
 * Each is a Wikimedia Commons photograph under CC BY-SA, CC BY, CC0 or public domain, resized to 640 px
 * wide and re-encoded as WebP (which removes EXIF and GPS metadata), self-hosted under /images/places so
 * the site never hotlinks. Licence and author come from the file's Commons metadata, not guesses.
 * The destination page lists every credit under "Photo credits" (PhotoCredits) and Docs/Image-Credits.md
 * records them. Never add an image here without its licence record.
 *
 * Keyed by the guide entry's English title (titles are unique across destinations).
 */
export interface PlaceImage {
  src: string;
  width: number;
  height: number;
  credit: DestinationImage['credit'];
}

const PLACE_IMAGES: Record<string, PlaceImage> = {
  Nilachal: {
    src: '/images/places/nilachal.webp',
    width: 640,
    height: 426,
    credit: {
      author: 'Moheen Reeyad',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Nilachal,_Bandarban_(2Q7A0635).jpg',
    },
  },
  Nilgiri: {
    src: '/images/places/nilgiri.webp',
    width: 640,
    height: 360,
    credit: {
      author: 'Tanvir Rahat',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Nilgiri,_Bandarban,_Bangladesh_3.jpg',
    },
  },
  'Boga Lake': {
    src: '/images/places/boga-lake.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'Masum Ibn Musa',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Boga_Lake_at_Bandarban,_Bangladesh.JPG',
    },
  },
  Keokradong: {
    src: '/images/places/keokradong.webp',
    width: 640,
    height: 360,
    credit: {
      author: 'Shamim2838',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Keokradong,_Ruma,_Bandarban,_Bangladesh.jpg',
    },
  },
  'Nafakhum Falls': {
    src: '/images/places/nafakhum-falls.webp',
    width: 640,
    height: 470,
    credit: {
      author: 'Asikul Islam Himel',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Nafakhum_falls.jpg',
    },
  },
  'Laboni beach': {
    src: '/images/places/laboni-beach.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'কুউ পুলক',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Evening_sports,_Laboni_beach.jpg',
    },
  },
  'Sugandha beach': {
    src: '/images/places/sugandha-beach.webp',
    width: 640,
    height: 360,
    credit: {
      author: 'Munshimiyan',
      licence: 'CC0',
      licenceUrl: 'https://creativecommons.org/publicdomain/zero/1.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Sugandha_Beach,_Cox%27s_Bazar.jpg',
    },
  },
  'Kolatoli beach': {
    src: '/images/places/kolatoli-beach.webp',
    width: 640,
    height: 424,
    credit: {
      author: 'Thomas Faraday',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Kolatoli,_Cox%27s_Bazar_Sea_Beach.jpg',
    },
  },
  'Marine Drive': {
    src: '/images/places/marine-drive.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'Rocky Masum',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Marine_drive,_Cox%27s_Bazar.jpg',
    },
  },
  'Himchari National Park': {
    src: '/images/places/himchari.webp',
    width: 640,
    height: 426,
    credit: {
      author: 'Moheen Reeyad',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Himchari_Waterfall_(01).jpg',
    },
  },
  'Inani beach': {
    src: '/images/places/inani-beach.webp',
    width: 640,
    height: 426,
    credit: {
      author: 'Arjit Chowdhury',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Inani_Beach_in_the_day_(21_February_2014).jpg',
    },
  },
  Seafood: {
    src: '/images/places/seafood.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'আদিল',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Fish_market.JPG',
    },
  },
  'Ruilui Para': {
    src: '/images/places/ruilui-para.webp',
    width: 640,
    height: 426,
    credit: {
      author: 'Anica Tabassum',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Sajek_Valley,_Rangamati,Bangladesh.jpg',
    },
  },
  'Konglak Para': {
    src: '/images/places/konglak-para.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'Rezuan Chowdhury',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Konglak_para,_Sajek.jpg',
    },
  },
  Karamjal: {
    src: '/images/places/karamjal.webp',
    width: 640,
    height: 426,
    credit: {
      author: 'Umme Saimum',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Before_Sunset_-_Karamjal_at_Sundarbans.png',
    },
  },
  Kotka: {
    src: '/images/places/kotka.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'Zeesan R Chowdhury',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Morning_at_Kotka,_Sundarbans.JPG',
    },
  },
  Kochikhali: {
    src: '/images/places/kochikhali.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'মঈনুল',
      licence: 'CC BY-SA 3.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/3.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Sun_Set_in_Sundarbans.jpg',
    },
  },
  'Hiron Point': {
    src: '/images/places/hiron-point.webp',
    width: 640,
    height: 480,
    credit: {
      author: 'MD AMANAT ULLAH',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Excoecharia_forest_with_sand_dunes_at_Hiron_Point_in_Sundarbans.jpg',
    },
  },
  'Ratargul Swamp Forest': {
    src: '/images/places/ratargul.webp',
    width: 640,
    height: 454,
    credit: {
      author: 'Abdulmominbd',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Ratargul_0276.jpg',
    },
  },
  Jaflong: {
    src: '/images/places/jaflong.webp',
    width: 640,
    height: 360,
    credit: {
      author: 'Rocky Masum',
      licence: 'CC BY-SA 4.0',
      licenceUrl: 'https://creativecommons.org/licenses/by-sa/4.0/',
      source: 'https://commons.wikimedia.org/wiki/File:Tea_Garden_of_Jaflong.jpg',
    },
  },
  'Shatkora curry': {
    src: '/images/places/shatkora.webp',
    width: 640,
    height: 302,
    credit: {
      author: 'Akhtar Owais Ahmed / Flickr user: bandashing',
      licence: 'CC BY 2.0',
      licenceUrl: 'https://creativecommons.org/licenses/by/2.0/',
      source: 'https://commons.wikimedia.org/wiki/File:%EA%A0%A2%EA%A0%A3%EA%A0%94%EA%A0%87%EA%A0%A0%EA%A0%A3.jpg',
    },
  },
};

export function placeImage(titleEn: string): PlaceImage | undefined {
  return PLACE_IMAGES[titleEn];
}

/** Every place photo with its guide entry's English title (credits, tests). */
export function allPlaceImages(): [string, PlaceImage][] {
  return Object.entries(PLACE_IMAGES);
}
