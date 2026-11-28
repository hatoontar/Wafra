// src/utils/cropImages.ts
//
// The photo of each crop (shown when a farmer adds a crop, and in the crops list).
// The key is the crop name written in its simplest form, so أ/ا and ة/ه spellings both match.

import type { ImageSourcePropType } from 'react-native';

function simplify(name: string) {
  return name
    .replace(/[\u064B-\u0652]/g, '')
    .replace(/[أإآ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .replace(/\s+/g, ' ')
    .trim();
}

const IMAGES: Record<string, ImageSourcePropType> = {
  'باذنجان': require('../../assets/images/crops/crop-eggplant.webp'),
  'بصل احمر': require('../../assets/images/crops/crop-red-onion.webp'),
  'بصل اخضر': require('../../assets/images/crops/crop-green-onion.webp'),
  'بطاطس': require('../../assets/images/crops/crop-potato.webp'),
  'بطيخ': require('../../assets/images/crops/crop-watermelon.webp'),
  'بقدونس': require('../../assets/images/crops/crop-parsley.webp'),
  'تين': require('../../assets/images/crops/crop-fig.webp'),
  'ثوم': require('../../assets/images/crops/crop-garlic.webp'),
  'جرجير': require('../../assets/images/crops/crop-arugula.webp'),
  'جزر': require('../../assets/images/crops/crop-carrot.webp'),
  'خس': require('../../assets/images/crops/crop-lettuce.webp'),
  'خلاص': require('../../assets/images/crops/crop-khalas.webp'),
  'خيار': require('../../assets/images/crops/crop-cucumber.webp'),
  'ذره': require('../../assets/images/crops/crop-corn.webp'),
  'رمان': require('../../assets/images/crops/crop-pomegranate.webp'),
  'سكري': require('../../assets/images/crops/crop-sukkari.webp'),
  'شمام': require('../../assets/images/crops/crop-melon.webp'),
  'شمندر': require('../../assets/images/crops/crop-beet.webp'),
  'صقعي': require('../../assets/images/crops/crop-sagai.webp'),
  'طماطم': require('../../assets/images/crops/crop-tomato.webp'),
  'عجوه': require('../../assets/images/crops/crop-ajwa.webp'),
  'قمح': require('../../assets/images/crops/crop-wheat.webp'),
  'كراث': require('../../assets/images/crops/crop-leek.webp'),
  'كوسه': require('../../assets/images/crops/crop-zucchini.webp'),
  'ليمون اخضر': require('../../assets/images/crops/crop-lime.webp'),
  'مجدول': require('../../assets/images/crops/crop-majdool.webp'),
  'ملوخيه': require('../../assets/images/crops/crop-molokhia.webp'),
  'نعناع': require('../../assets/images/crops/crop-mint.webp'),
};

// Returns the crop's photo, or null when the name has none.
export function getCropImage(name: string | undefined | null): ImageSourcePropType | null {
  if (!name) return null;
  return IMAGES[simplify(name)] ?? null;
}
