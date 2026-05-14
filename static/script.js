const statusTextEl = document.getElementById("status-text");
const categoriesEl = document.getElementById("categories");

async function fetchJson(path) {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${response.statusText}`);
  }
  return response.json();
}

function createCell(tag, text) {
  const cell = document.createElement(tag);
  cell.textContent = text;
  return cell;
}

function renderCategory(title, metricLabel, rows) {
  const section = document.createElement("section");
  section.className = "card";

  const header = document.createElement("h2");
  header.textContent = title;
  section.appendChild(header);

  const table = document.createElement("table");
  const thead = document.createElement("thead");
  const headerRow = document.createElement("tr");
  headerRow.appendChild(createCell("th", "Rank"));
  headerRow.appendChild(createCell("th", "Player"));
  headerRow.appendChild(createCell("th", metricLabel));
  thead.appendChild(headerRow);
  table.appendChild(thead);

  const tbody = document.createElement("tbody");
  if (!rows || rows.length === 0) {
    const emptyRow = document.createElement("tr");
    const emptyCell = document.createElement("td");
    emptyCell.colSpan = 3;
    emptyCell.textContent = "No data available.";
    emptyRow.appendChild(emptyCell);
    tbody.appendChild(emptyRow);
  } else {
    rows.forEach((row, index) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("td", String(index + 1)));
      tr.appendChild(createCell("td", row.name));
      tr.appendChild(createCell("td", row.value));
      tbody.appendChild(tr);
    });
  }

  table.appendChild(tbody);
  section.appendChild(table);
  categoriesEl.appendChild(section);
}

async function refreshData() {
  try {
    statusTextEl.innerHTML = "<p>Refreshing data...</p>";
    const response = await fetch("/api/refresh", { method: "POST" });
    if (!response.ok) {
      throw new Error(`Request failed: ${response.status} ${response.statusText}`);
    }
    await loadData();
  } catch (error) {
    statusTextEl.innerHTML = `<p id="error">Unable to refresh data: ${error.message}</p>`;
  }
}

async function loadData() {
  try {
    statusTextEl.innerHTML = "<p>Loading top 10 category leaders...</p>";
    const categories = await fetchJson("/api/categories");

    categoriesEl.innerHTML = "";
    renderCategory("Goals", "Goals", categories.goals);
    renderCategory("Assists", "Assists", categories.assists);
    renderCategory("Points", "Points", categories.points);
    renderCategory("Penalty Minutes", "PIM", categories.penalty_minutes);
    renderCategory("Games Played", "Games", categories.games_played);
    renderCategory("Goalie Wins", "Wins", categories.wins);

    statusTextEl.innerHTML = "<p>Top 10 leaders loaded.</p>";
  } catch (error) {
    statusTextEl.innerHTML = `<p id="error">Unable to load data: ${error.message}</p>`;
    categoriesEl.innerHTML = "";
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const refreshButton = document.getElementById("refresh-button");
  if (refreshButton) {
    refreshButton.addEventListener("click", refreshData);
  }
  loadData();
});
