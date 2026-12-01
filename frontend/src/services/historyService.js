/**
 * Search History Persistence Service
 * Stores, queries, and manages question-answering sessions in localStorage.
 */

const STORAGE_KEY = "multirag_search_history_v1";
const MAX_HISTORY_ITEMS = 100;

export function getSearchHistory() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (error) {
    console.error("Failed to load search history from localStorage:", error);
    return [];
  }
}

/**
 * Save a new successful Q&A interaction to history
 */
export function saveHistoryItem({ question, answer, language, sources = [], top_k = 3, mode, sourceLabel, documentFilter }) {
  if (!question || !answer) return null;

  try {
    const history = getSearchHistory();
    const newItem = {
      id: `hist_${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
      question: question.trim(),
      answer,
      language,
      sources: Array.isArray(sources) ? sources : [],
      top_k,
      mode,
      sourceLabel,
      documentFilter,
      timestamp: new Date().toISOString(),
    };

    // Prepend new item and enforce maximum limit
    const updated = [newItem, ...history].slice(0, MAX_HISTORY_ITEMS);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
    return newItem;
  } catch (error) {
    console.error("Failed to save search history item:", error);
    return null;
  }
}

/**
 * Remove a single history item by id
 */
export function deleteHistoryItem(id) {
  try {
    const history = getSearchHistory();
    const updated = history.filter((item) => item.id !== id);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
    return updated;
  } catch (error) {
    console.error("Failed to delete history item:", error);
    return getSearchHistory();
  }
}

/**
 * Clear all history
 */
export function clearAllHistory() {
  try {
    localStorage.removeItem(STORAGE_KEY);
    return [];
  } catch (error) {
    console.error("Failed to clear search history:", error);
    return [];
  }
}

/**
 * Filter history items by search query and optional language filter
 */
export function filterHistory(history, query = "", languageFilter = "all") {
  let filtered = history;

  if (languageFilter && languageFilter !== "all") {
    filtered = filtered.filter(
      (item) => (item.language || "").toLowerCase() === languageFilter.toLowerCase()
    );
  }

  const q = query.trim().toLowerCase();
  if (q) {
    filtered = filtered.filter(
      (item) =>
        item.question.toLowerCase().includes(q) ||
        item.answer.toLowerCase().includes(q) ||
        (item.sources && item.sources.some((s) => (s.source || "").toLowerCase().includes(q)))
    );
  }

  return filtered;
}
