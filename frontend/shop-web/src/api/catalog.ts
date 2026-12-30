import http from './http'
import type { Category, PageResult, Product, ProductDetail } from '@/types/catalog'

export interface ProductQuery {
  category_id?: number
  keyword?: string
  page?: number
  page_size?: number
}

const CATEGORY_CACHE_TTL_MS = 5 * 60 * 1000
let cachedCategories: Category[] | null = null
let cachedCategoriesAt = 0
let inflightCategories: Promise<Category[]> | null = null

export const catalogApi = {
  async categories(force = false): Promise<Category[]> {
    const now = Date.now()
    if (!force && cachedCategories && now - cachedCategoriesAt < CATEGORY_CACHE_TTL_MS) {
      return cachedCategories
    }
    if (!force && inflightCategories) {
      return inflightCategories
    }
    inflightCategories = http
      .get<Category[]>('/api/catalog/categories')
      .then(({ data }) => {
        cachedCategories = data
        cachedCategoriesAt = Date.now()
        return data
      })
      .finally(() => {
        inflightCategories = null
      })
    return inflightCategories
  },
  async products(params: ProductQuery = {}): Promise<PageResult<Product>> {
    const { data } = await http.get<PageResult<Product>>('/api/catalog/products', { params })
    return data
  },
  async product(id: number | string): Promise<ProductDetail> {
    const { data } = await http.get<ProductDetail>(`/api/catalog/products/${id}`)
    return data
  },
}
