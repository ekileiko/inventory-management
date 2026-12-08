<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budgetTitle') }}</h3>
        </div>
        <div class="budget-control">
          <label class="budget-label" for="restock-budget">
            {{ t('restocking.budgetLabel') }}:
            <strong class="budget-value">{{ formatMoney(budget) }}</strong>
          </label>
          <input
            id="restock-budget"
            v-model.number="budget"
            type="range"
            class="budget-slider"
            min="0"
            :max="sliderMax"
            step="100"
            :aria-label="t('restocking.budgetSliderLabel')"
          />
          <div class="budget-hint">
            {{ t('restocking.maxBudgetHint', { amount: formatMoney(maxBudget) }) }}
          </div>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.stats.budget') }}</div>
          <div class="stat-value">{{ formatMoney(budget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.stats.recommendedTotal') }}</div>
          <div class="stat-value">{{ formatMoney(totalCost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.stats.remaining') }}</div>
          <div class="stat-value">{{ formatMoney(remainingBudget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.stats.items') }}</div>
          <div class="stat-value">{{ items.length }}</div>
        </div>
      </div>

      <div v-if="orderSuccess" class="success-banner" role="status">
        <span>{{ t('restocking.orderSuccess', { orderNumber: orderSuccess.order_number }) }}</span>
        <router-link to="/orders" class="banner-link">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="orderError" class="error" role="alert">{{ orderError }}</div>
      <div v-if="refreshError" class="error" role="alert">{{ refreshError }}</div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ items.length }})</h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="placeOrderDisabled"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="items.length === 0" class="empty-state">{{ t('restocking.empty') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.rank') }}</th>
                <th>{{ t('restocking.table.product') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.sku">
                <td><strong>{{ item.priority_rank }}</strong></td>
                <td>{{ translateProductName(item.name) }}</td>
                <td>
                  <span :class="['badge', getTrendClass(item.trend)]">
                    {{ t(`trends.${item.trend}`) }}
                  </span>
                </td>
                <td class="num">{{ item.quantity }}</td>
                <td class="num">{{ formatMoney(item.unit_cost, 2) }}</td>
                <td class="num"><strong>{{ formatMoney(item.line_total, 2) }}</strong></td>
                <td class="num">{{ t('restocking.leadTimeDays', { days: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const DEBOUNCE_MS = 250

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const refreshError = ref(null)

    const budget = ref(0)
    const maxBudget = ref(0)
    const items = ref([])
    const totalCost = ref(0)
    const remainingBudget = ref(0)

    const submitting = ref(false)
    const orderSuccess = ref(null)
    const orderError = ref(null)

    // Budget the currently displayed items were computed for (from the response, not the live slider).
    // This is what gets POSTed, so the order always matches what the user sees in the table.
    const displayedBudget = ref(null)
    // True while a debounce timer is armed or a recommendations request is in flight,
    // i.e. whenever the table may not match the slider.
    const refreshing = ref(false)
    // True after a successful order until the budget changes; prevents an identical duplicate order
    // (the list is unchanged after success, so nothing else would disable the button).
    const orderPlaced = ref(false)

    const placeOrderDisabled = computed(
      () => items.value.length === 0 || submitting.value || refreshing.value || orderPlaced.value || displayedBudget.value === null
    )

    // Backend error text is English only, so append raw error messages in the en locale only.
    const withDetail = (prefix, err) =>
      currentLocale.value === 'en' && err && err.message ? `${prefix}: ${err.message}` : prefix

    // Slider upper bound: max_budget rounded up to the next 100 so the full list is reachable with step=100
    const sliderMax = computed(() => Math.ceil(maxBudget.value / 100) * 100)

    // Amounts are USD from the API; the helpers convert to JPY when the locale is Japanese.
    // Decimals only apply to USD (JPY is always whole yen).
    const formatMoney = (amount, decimals = 0) => {
      return decimals > 0
        ? formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)
        : formatCurrency(amount, currentCurrency.value)
    }

    // Map trend to the shared badge colors: increasing=green, stable=blue, decreasing=yellow
    const getTrendClass = (trend) => {
      const trendMap = { increasing: 'success', stable: 'info', decreasing: 'warning' }
      return trendMap[trend] || 'info'
    }

    // Out-of-order protection: every request gets an id and only the latest one may write state.
    let requestSeq = 0
    // Budget of the most recent request; lets the watcher skip a refetch for the initial value we set ourselves.
    let lastRequestedBudget = null
    let debounceTimer = null
    // Whether the latest request (by seq) is still pending
    let requestInFlight = false

    const fetchRecommendations = async (budgetValue) => {
      const seq = ++requestSeq
      lastRequestedBudget = budgetValue
      requestInFlight = true
      refreshing.value = true
      try {
        const data = await api.getRestockRecommendations(budgetValue)
        if (seq !== requestSeq) return // a newer request superseded this one
        items.value = data.items
        totalCost.value = data.total_cost
        remainingBudget.value = data.remaining_budget
        displayedBudget.value = data.budget
        refreshError.value = null
      } catch (err) {
        if (seq !== requestSeq) return
        refreshError.value = withDetail(t('restocking.loadError'), err)
      } finally {
        // Superseded requests must not clear the flag; only the latest one does.
        if (seq === requestSeq) {
          requestInFlight = false
          // A newly armed debounce timer means the table is already stale again
          refreshing.value = debounceTimer !== null
        }
      }
    }

    const init = async () => {
      try {
        // No budget -> full list, only used to learn max_budget
        const full = await api.getRestockRecommendations()
        maxBudget.value = full.max_budget
        // Start at roughly half the maximum, rounded to the slider step of 100
        budget.value = Math.round(full.max_budget / 2 / 100) * 100
        await fetchRecommendations(budget.value)
      } catch (err) {
        error.value = withDetail(t('restocking.loadError'), err)
      } finally {
        loading.value = false
      }
    }

    watch(budget, (value) => {
      // Always cancel the pending timer first: otherwise a stale timer for an intermediate value
      // (e.g. 1000 -> 2000 -> back to 1000) would still fire and overwrite the table.
      clearTimeout(debounceTimer)
      debounceTimer = null
      // Any budget change allows a new order
      orderPlaced.value = false
      if (value === lastRequestedBudget) {
        // Slider is back on the value we already requested/displayed; nothing to fetch.
        // Stay in "refreshing" only if that request is still in flight.
        refreshing.value = requestInFlight
        return
      }
      refreshing.value = true
      debounceTimer = setTimeout(() => {
        debounceTimer = null
        fetchRecommendations(value)
      }, DEBOUNCE_MS)
    })

    const placeOrder = async () => {
      if (placeOrderDisabled.value) return
      submitting.value = true
      orderError.value = null
      orderSuccess.value = null
      try {
        const order = await api.createRestockOrder({
          budget: displayedBudget.value, // matches items, unlike the live slider value
          items: items.value.map(({ sku, quantity }) => ({ sku, quantity }))
        })
        orderSuccess.value = order
        orderPlaced.value = true
        // Refresh right away (no timer is armed: the button was disabled while one was pending)
        await fetchRecommendations(displayedBudget.value)
      } catch (err) {
        // Backend 400 details are English-only, so show a translated generic message instead
        orderError.value = err.response && err.response.status === 400
          ? t('restocking.orderRejected')
          : withDetail(t('restocking.orderError'), err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(init)
    onBeforeUnmount(() => {
      clearTimeout(debounceTimer)
      requestSeq++ // drop any in-flight response
    })

    return {
      t,
      translateProductName,
      loading,
      error,
      refreshError,
      budget,
      maxBudget,
      sliderMax,
      items,
      totalCost,
      remainingBudget,
      submitting,
      placeOrderDisabled,
      orderSuccess,
      orderError,
      formatMoney,
      getTrendClass,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-control {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.budget-label {
  font-size: 0.938rem;
  color: #64748b;
}

.budget-value {
  color: #0f172a;
  font-size: 1.25rem;
  margin-left: 0.25rem;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
}

.budget-hint {
  font-size: 0.813rem;
  color: #64748b;
}

.num {
  text-align: right;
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
  transition: background 0.2s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  padding: 1rem;
  border-radius: 8px;
  margin-bottom: 1.25rem;
  font-size: 0.938rem;
}

.banner-link {
  color: #065f46;
  font-weight: 600;
  text-decoration: underline;
}

.empty-state {
  text-align: center;
  padding: 2rem;
  color: #64748b;
  font-size: 0.938rem;
}
</style>
