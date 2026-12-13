import fotoHidangan from "../assets/foto-hidangan.png";
import fotoHidangan2 from "../assets/foto-hidangan-2.png";
import fotoHidangan3 from "../assets/foto-hidangan-3.png";

const MENU_IMAGE_RULES: Array<{ keywords: string[]; image: string }> = [
  // Hidangan khas dengan aset lokal bawaan
  { keywords: ["gado-gado", "gado"], image: fotoHidangan },
  { keywords: ["pepes"], image: fotoHidangan2 },
  { keywords: ["soto"], image: fotoHidangan3 },

  // Telur lebih dulu agar "Telur Ayam Rebus" tidak tertangkap rule "ayam rebus"
  { keywords: ["telur dadar"], image: "/menu-images/telur-dadar.jpg" },
  { keywords: ["telur"], image: "/menu-images/telur-rebus.jpg" },

  // Lauk hewani & nabati (urutkan dari yang paling spesifik)
  {
    keywords: ["dada ayam panggang", "ayam panggang", "ayam bakar"],
    image: "/menu-images/dada-ayam-panggang.jpg",
  },
  {
    keywords: ["dada ayam rebus", "ayam rebus", "skinless"],
    image: "/menu-images/dada-ayam-rebus.jpg",
  },
  { keywords: ["ayam"], image: "/menu-images/dada-ayam-panggang.jpg" },
  {
    keywords: ["daging sapi", "sapi", "steak"],
    image: "/menu-images/daging-sapi-panggang.jpg",
  },
  { keywords: ["nila"], image: "/menu-images/ikan-nila-bakar.jpg" },
  { keywords: ["salmon"], image: "/menu-images/ikan-salmon-panggang.jpg" },
  { keywords: ["ikan"], image: "/menu-images/ikan-nila-bakar.jpg" },
  { keywords: ["tempe goreng"], image: "/menu-images/tempe-goreng.jpg" },
  { keywords: ["tempe"], image: "/menu-images/tempe-bacem.jpg" },
  { keywords: ["tahu"], image: "/menu-images/tahu-kukus.jpg" },

  // Sayuran nusantara
  { keywords: ["brokoli"], image: "/menu-images/brokoli-kukus.jpg" },
  { keywords: ["capcay"], image: "/menu-images/capcay-kuah.jpg" },
  { keywords: ["sayur asem"], image: "/menu-images/sayur-asem.jpg" },
  { keywords: ["bayam", "sayur bening"], image: "/menu-images/sayur-bayam.jpg" },
  { keywords: ["kangkung"], image: "/menu-images/tumis-kangkung.jpg" },

  // Makanan pokok
  { keywords: ["nasi merah"], image: "/menu-images/nasi-merah.jpg" },
  { keywords: ["nasi putih", "nasi"], image: "/menu-images/nasi-putih.jpg" },
  { keywords: ["oatmeal", "oat"], image: "/menu-images/oatmeal.jpg" },
  { keywords: ["roti"], image: "/menu-images/roti-gandum.jpg" },
  { keywords: ["kentang"], image: "/menu-images/kentang-rebus.jpg" },
  { keywords: ["ubi"], image: "/menu-images/ubi-jalar.jpg" },

  // Buah-buahan & camilan sehat
  { keywords: ["alpukat"], image: "/menu-images/alpukat.jpg" },
  { keywords: ["apel"], image: "/menu-images/apel.jpg" },
  { keywords: ["jeruk"], image: "/menu-images/jeruk.jpg" },
  { keywords: ["pepaya"], image: "/menu-images/pepaya.jpg" },
  { keywords: ["pisang"], image: "/menu-images/pisang.jpg" },
  { keywords: ["almond", "kacang"], image: "/menu-images/almond.jpg" },
  { keywords: ["edamame"], image: "/menu-images/edamame.jpg" },
  { keywords: ["yogurt", "yoghurt"], image: "/menu-images/greek-yogurt.jpg" },
];

const CATEGORY_FALLBACK_IMAGES: Record<string, string> = {
  lauk: "/menu-images/dada-ayam-panggang.jpg",
  pokok: "/menu-images/nasi-merah.jpg",
  sayur: "/menu-images/capcay-kuah.jpg",
  buah: "/menu-images/apel.jpg",
  camilan: "/menu-images/greek-yogurt.jpg",
};

function matchesKeyword(normalizedName: string, keyword: string): boolean {
  const escaped = keyword.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?:^|[^a-z0-9])${escaped}(?:$|[^a-z0-9])`).test(
    normalizedName
  );
}

/**
 * Memilih foto makanan yang sesuai dengan nama hidangan (dan kategori sebagai fallback).
 */
export function resolveMenuImage(name: string, category?: string): string {
  const normalizedName = name.trim().toLowerCase();

  for (const rule of MENU_IMAGE_RULES) {
    if (rule.keywords.some((kw) => matchesKeyword(normalizedName, kw))) {
      return rule.image;
    }
  }

  const normalizedCategory = (category || "").trim().toLowerCase();
  if (normalizedCategory && CATEGORY_FALLBACK_IMAGES[normalizedCategory]) {
    return CATEGORY_FALLBACK_IMAGES[normalizedCategory];
  }

  return "/menu-images/dada-ayam-panggang.jpg";
}
