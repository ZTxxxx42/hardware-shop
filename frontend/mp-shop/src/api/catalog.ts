import { request } from './http'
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
  categories(force = false): Promise<Category[]> {
    const now = Date.now()
    if (!force && cachedCategories && now - cachedCategoriesAt < CATEGORY_CACHE_TTL_MS) {
      return Promise.resolve(cachedCategories)
    }
    if (!force && inflightCategories) {
      return inflightCategories
    }
    inflightCategories = request<Category[]>({ url: '/api/catalog/categories' })
      .then((data) => {
        cachedCategories = data
        cachedCategoriesAt = Date.now()
        return data
      })
      .finally(() => {
        inflightCategories = null
      })
    return inflightCategories
  },
  products(params: ProductQuery = {}): Promise<PageResult<Product>> {
    return request<PageResult<Product>>({
      url: '/api/catalog/products',
      data: params as unknown as Record<string, unknown>,
    })
  },
  product(id: number | string): Promise<ProductDetail> {
    return request<ProductDetail>({ url: `/api/catalog/products/${id}` })
  },
}
