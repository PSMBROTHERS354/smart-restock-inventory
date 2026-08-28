import { getCategoryMeta } from '../lib/categories'

export function CategoryBadge({ category, size = 36, iconSize }) {
  const { color, icon: Icon } = getCategoryMeta(category)
  const resolvedIconSize = iconSize || Math.round(size * 0.55)
  return (
    <span
      className="inline-flex items-center justify-center rounded-full shrink-0"
      style={{ backgroundColor: color, width: size, height: size }}
      title={category}
    >
      <Icon color="#FFFFFF" size={resolvedIconSize} strokeWidth={2.25} />
    </span>
  )
}
