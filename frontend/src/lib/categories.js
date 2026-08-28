import { Cpu, ShoppingBasket, Sparkles, Home, Dumbbell, Car, Shirt, Paperclip } from 'lucide-react'

export const CATEGORY_META = {
  Electronics: { color: '#2F6FED', icon: Cpu },
  Groceries: { color: '#3FA796', icon: ShoppingBasket },
  'Health & Beauty': { color: '#E85D9E', icon: Sparkles },
  'Home & Garden': { color: '#5FA85E', icon: Home },
  Sports: { color: '#F5A623', icon: Dumbbell },
  Automotive: { color: '#6B5FCC', icon: Car },
  Clothing: { color: '#E8543A', icon: Shirt },
  'Office Supplies': { color: '#4FA8C9', icon: Paperclip },
}

export const DEFAULT_CATEGORY_COLOR = '#6B7688'

export function getCategoryMeta(category) {
  return CATEGORY_META[category] || { color: DEFAULT_CATEGORY_COLOR, icon: Paperclip }
}

export const CATEGORY_ORDER = Object.keys(CATEGORY_META)
