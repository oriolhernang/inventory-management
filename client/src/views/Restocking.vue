<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-row">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ money(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          class="budget-slider"
          min="0"
          :max="sliderMax"
          :step="BUDGET_STEP"
          :aria-valuetext="money(budget)"
        />
        <div class="budget-scale">
          <span>{{ money(0) }}</span>
          <span>{{ money(sliderMax) }}</span>
        </div>
        <p class="budget-hint">{{ t('restocking.budgetHint') }}</p>
        <p class="budget-hint">{{ t('restocking.maxBudget', { amount: money(plan.max_budget) }) }}</p>
        <p class="budget-hint muted">{{ t('restocking.filtersNote') }}</p>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.totalCost') }}</div>
          <div class="stat-value">{{ money(plan.total_cost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(plan.remaining) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.itemsToRestock') }}</div>
          <div class="stat-value">{{ plan.items.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ plan.items.length }})</h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="plan.items.length === 0 || placing || refreshing"
            @click="placeOrder"
          >
            {{ placing ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="placedOrder" class="notice success" role="status">
          {{ t('restocking.orderPlaced', { number: placedOrder.order_number, days: placedOrder.lead_time_days }) }}
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>
        <div v-if="placeError" class="notice danger" role="alert">{{ placeError }}</div>

        <p v-if="plan.items.length === 0" class="empty">{{ t('restocking.noRecommendations') }}</p>
        <div v-else class="table-container" :class="{ refreshing }">
          <table class="restock-table">
            <thead>
              <tr>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th class="num">{{ t('restocking.table.demandIncrease') }}</th>
                <th class="num">{{ t('restocking.table.quantity') }}</th>
                <th class="num">{{ t('restocking.table.unitCost') }}</th>
                <th class="num">{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.supplier') }}</th>
                <th class="num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in plan.items" :key="item.sku">
                <td><strong>{{ translateProductName(item.name) }}</strong></td>
                <td class="sku">{{ item.sku }}</td>
                <td><span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span></td>
                <td class="num">+{{ item.demand_increase }}</td>
                <td class="num">
                  {{ item.quantity }}
                  <span v-if="item.partial" class="badge warning partial">{{ t('restocking.partial') }}</span>
                </td>
                <td class="num">{{ money(item.unit_cost, 2) }}</td>
                <td class="num"><strong>{{ money(item.line_total, 2) }}</strong></td>
                <td>{{ item.supplier_name }}</td>
                <td class="num">{{ t('orders.submittedOrders.leadTimeDays', { days: item.lead_time_days }) }}</td>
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
import { formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 100
const DEBOUNCE_MS = 250

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const refreshing = ref(false)
    const placing = ref(false)
    const placeError = ref(null)
    const placedOrder = ref(null)

    // Budget is always held in USD; only the display is converted.
    const budget = ref(0)
    const plan = ref({ budget: 0, max_budget: 0, total_cost: 0, remaining: 0, items: [] })

    // Round the slider's upper bound up to a whole step so the top position covers every increase.
    const sliderMax = computed(() => Math.ceil(plan.value.max_budget / BUDGET_STEP) * BUDGET_STEP)

    const money = (amount, decimals = 0) =>
      formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)

    // Each request gets an id so a slow, stale response cannot overwrite a newer one.
    let requestId = 0
    const fetchPlan = async (value) => {
      const id = ++requestId
      const result = await api.getRestockRecommendations(value)
      if (id === requestId) plan.value = result
    }

    const loadInitial = async () => {
      try {
        loading.value = true
        error.value = null
        // A zero budget returns max_budget, which we use to start the slider at half.
        const initial = await api.getRestockRecommendations(0)
        budget.value = Math.round(initial.max_budget / 2 / BUDGET_STEP) * BUDGET_STEP
        await fetchPlan(budget.value)
      } catch (err) {
        error.value = 'Failed to load restocking recommendations: ' + err.message
        console.error('Restocking load error:', err)
      } finally {
        loading.value = false
      }
    }

    let debounceTimer = null
    watch(budget, (value) => {
      if (loading.value) return
      placedOrder.value = null
      placeError.value = null
      refreshing.value = true
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(async () => {
        try {
          await fetchPlan(value)
        } catch (err) {
          placeError.value = t('restocking.orderFailed', { message: err.message })
        } finally {
          refreshing.value = false
        }
      }, DEBOUNCE_MS)
    })

    const placeOrder = async () => {
      try {
        placing.value = true
        placeError.value = null
        placedOrder.value = await api.createRestockOrder(budget.value)
      } catch (err) {
        const message = err.response?.data?.detail || err.message
        placeError.value = t('restocking.orderFailed', { message })
      } finally {
        placing.value = false
      }
    }

    onMounted(loadInitial)
    onBeforeUnmount(() => clearTimeout(debounceTimer))

    return {
      t,
      translateProductName,
      BUDGET_STEP,
      loading,
      error,
      refreshing,
      placing,
      placeError,
      placedOrder,
      budget,
      plan,
      sliderMax,
      money,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.25rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.budget-hint {
  margin: 0.5rem 0 0;
  font-size: 0.875rem;
  color: #334155;
}

.budget-hint.muted {
  color: #64748b;
}

.place-order-btn {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 8px;
  padding: 0.6rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.notice {
  border-radius: 8px;
  padding: 0.75rem 1rem;
  margin-bottom: 1rem;
  font-size: 0.875rem;
}

.notice.success {
  background: #d1fae5;
  color: #065f46;
}

.notice.success a {
  color: #065f46;
  font-weight: 600;
  margin-left: 0.5rem;
}

.notice.danger {
  background: #fecaca;
  color: #991b1b;
}

.empty {
  color: #64748b;
  margin: 0.5rem 0;
}

.table-container.refreshing {
  opacity: 0.6;
  transition: opacity 0.15s;
}

.restock-table {
  width: 100%;
}

.restock-table .num {
  text-align: right;
  white-space: nowrap;
}

.restock-table .sku {
  color: #64748b;
  font-family: ui-monospace, Consolas, monospace;
  font-size: 0.8125rem;
  white-space: nowrap;
}

.badge.partial {
  margin-left: 0.375rem;
}
</style>
