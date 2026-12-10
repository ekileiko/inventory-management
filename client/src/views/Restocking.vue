<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div v-if="placedOrder" class="banner banner-success" role="status">
        <span>{{ t('restocking.success', { orderNumber: placedOrder.order_number }) }}</span>
        <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="submitError" class="banner banner-error" role="alert">{{ submitError }}</div>

      <div class="card budget-card">
        <label for="budget-slider" class="budget-label">{{ t('restocking.budgetLabel') }}</label>
        <div class="budget-control">
          <input
            id="budget-slider"
            v-model.number="budget"
            type="range"
            min="0"
            :max="maxBudget"
            :step="BUDGET_STEP"
            :disabled="submitting"
          />
          <span class="budget-value">{{ formatMoney(budget) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ formatMoney(budget) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.allocated') }}</div>
          <div class="stat-value">{{ formatMoney(allocated) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatMoney(remaining) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsRecommended') }}</div>
          <div class="stat-value">{{ recommendations.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="recommendations.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="recommendations.length === 0" class="empty-state">
          {{ t('restocking.empty') }}
        </div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="rec in recommendations" :key="rec.sku">
                <td><strong>{{ rec.sku }}</strong></td>
                <td>{{ translateProductName(rec.name) }}</td>
                <td>
                  <span :class="['badge', rec.trend]">{{ t(`trends.${rec.trend}`) }}</span>
                </td>
                <td>{{ rec.quantity }}</td>
                <td>{{ formatMoney(rec.unitCost, 2) }}</td>
                <td><strong>{{ formatMoney(rec.lineTotal, 2) }}</strong></td>
                <td>{{ rec.leadTimeDays }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 500
const TREND_ORDER = { increasing: 0, stable: 1, decreasing: 2 }

const toCents = (amount) => Math.round(amount * 100)

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(0)
    const submitting = ref(false)
    const submitError = ref(null)
    const placedOrder = ref(null)

    // Candidate items: desired quantity per forecast, sorted by priority
    // (trend: increasing -> stable -> decreasing, then growth % descending).
    const candidates = computed(() => {
      const growth = (f) => {
        if (f.current_demand > 0) return (f.forecasted_demand - f.current_demand) / f.current_demand
        return f.forecasted_demand > 0 ? Infinity : 0
      }
      return forecasts.value
        .map(f => ({
          sku: f.item_sku,
          name: f.item_name,
          trend: f.trend,
          unitCost: f.unit_cost,
          unitCents: toCents(f.unit_cost),
          leadTimeDays: f.lead_time_days,
          growth: growth(f),
          // Cover the forecast increase, with a minimum 10% buffer of forecasted demand
          quantity: Math.max(
            f.forecasted_demand - f.current_demand,
            Math.ceil(0.10 * f.forecasted_demand)
          )
        }))
        .filter(c => c.quantity > 0 && c.unitCents > 0)
        .sort((a, b) => {
          const byTrend = (TREND_ORDER[a.trend] ?? 3) - (TREND_ORDER[b.trend] ?? 3)
          if (byTrend !== 0) return byTrend
          if (a.growth === b.growth) return 0
          return b.growth > a.growth ? 1 : -1
        })
    })

    // Slider max: total cost of all candidates, rounded up to the next step
    const maxBudget = computed(() => {
      const totalCents = candidates.value.reduce((sum, c) => sum + c.quantity * c.unitCents, 0)
      return Math.max(BUDGET_STEP, Math.ceil(totalCents / 100 / BUDGET_STEP) * BUDGET_STEP)
    })

    // Greedy allocation in priority order. Money is tracked in integer cents to
    // avoid float drift. If an item's full quantity does not fit the remaining
    // budget, buy as many whole units as fit (skip if zero) and keep going, since
    // later (cheaper) items may still fit.
    const recommendations = computed(() => {
      let remainingCents = toCents(budget.value)
      const result = []
      for (const c of candidates.value) {
        const fullCents = c.quantity * c.unitCents
        let qty = c.quantity
        if (fullCents > remainingCents) {
          qty = Math.floor(remainingCents / c.unitCents)
        }
        if (qty <= 0) continue
        const lineCents = qty * c.unitCents
        remainingCents -= lineCents
        result.push({ ...c, quantity: qty, lineTotal: lineCents / 100 })
      }
      return result
    })

    const allocated = computed(() =>
      recommendations.value.reduce((sum, r) => sum + toCents(r.lineTotal), 0) / 100
    )
    const remaining = computed(() => (toCents(budget.value) - toCents(allocated.value)) / 100)

    const formatMoney = (amount, decimals = 0) =>
      formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
        // Default to ~50% of max, snapped to the slider step
        budget.value = Math.round(maxBudget.value * 0.5 / BUDGET_STEP) * BUDGET_STEP
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      if (recommendations.value.length === 0 || submitting.value) return
      submitting.value = true
      submitError.value = null
      placedOrder.value = null
      try {
        placedOrder.value = await api.createRestockingOrder({
          budget: budget.value,
          items: recommendations.value.map(r => ({ sku: r.sku, quantity: r.quantity }))
        })
      } catch (err) {
        // 400s carry a string detail; 422 validation errors carry an array of objects
        const detail = err.response?.data?.detail
        submitError.value = typeof detail === 'string' ? detail : err.message
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      BUDGET_STEP,
      loading,
      error,
      budget,
      maxBudget,
      recommendations,
      allocated,
      remaining,
      submitting,
      submitError,
      placedOrder,
      formatMoney,
      placeOrder,
      translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-label {
  display: block;
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  margin-bottom: 0.75rem;
}

.budget-control {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.budget-control input[type='range'] {
  flex: 1;
  accent-color: #3b82f6;
}

.budget-value {
  min-width: 110px;
  text-align: right;
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
}

.place-order-btn {
  padding: 0.5rem 1.25rem;
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 1.5rem;
  font-size: 0.875rem;
}

.banner-success {
  background: #d1fae5;
  border: 1px solid #10b981;
  color: #065f46;
}

.banner-success a {
  color: #065f46;
  font-weight: 600;
}

.banner-error {
  background: #fee2e2;
  border: 1px solid #ef4444;
  color: #991b1b;
}

.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}
</style>
