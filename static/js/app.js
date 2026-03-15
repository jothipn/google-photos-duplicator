/**
 * Review page interactivity
 */

function togglePhoto(card) {
  if (card.classList.contains("keep")) {
    // keep → skip (unselected)
    card.classList.remove("keep");
    card.classList.add("skip");
    card.querySelector(".keep-badge, .delete-badge").className = "badge bg-secondary keep-badge";
    card.querySelector(".keep-badge, .delete-badge").textContent = "Skip";
    card.querySelector(".delete-checkbox").checked = false;
  } else if (card.classList.contains("delete")) {
    // delete → keep
    card.classList.remove("delete");
    card.classList.add("keep");
    const badge = card.querySelector(".keep-badge, .delete-badge");
    badge.className = "badge bg-success keep-badge";
    badge.textContent = "Keep";
    card.querySelector(".delete-checkbox").checked = false;
  } else {
    // skip → delete
    card.classList.remove("skip");
    card.classList.add("delete");
    const badge = card.querySelector(".keep-badge, .delete-badge");
    badge.className = "badge bg-danger delete-badge";
    badge.textContent = "Delete";
    card.querySelector(".delete-checkbox").checked = true;
  }
  updateDeleteCount();
}

function keepFirst(btn) {
  const group = btn.closest(".group-card");
  const cards = group.querySelectorAll(".photo-card");
  cards.forEach((card, i) => {
    card.classList.remove("keep", "delete", "skip");
    const badge = card.querySelector(".keep-badge, .delete-badge");
    if (i === 0) {
      card.classList.add("keep");
      badge.className = "badge bg-success keep-badge";
      badge.textContent = "Keep";
      card.querySelector(".delete-checkbox").checked = false;
    } else {
      card.classList.add("delete");
      badge.className = "badge bg-danger delete-badge";
      badge.textContent = "Delete";
      card.querySelector(".delete-checkbox").checked = true;
    }
  });
  updateDeleteCount();
}

function deleteAll(btn) {
  const group = btn.closest(".group-card");
  const cards = group.querySelectorAll(".photo-card");
  cards.forEach(card => {
    card.classList.remove("keep", "delete", "skip");
    card.classList.add("delete");
    const badge = card.querySelector(".keep-badge, .delete-badge");
    badge.className = "badge bg-danger delete-badge";
    badge.textContent = "Delete";
    card.querySelector(".delete-checkbox").checked = true;
  });
  updateDeleteCount();
}

function skipGroup(btn) {
  const group = btn.closest(".group-card");
  const cards = group.querySelectorAll(".photo-card");
  cards.forEach(card => {
    card.classList.remove("keep", "delete", "skip");
    card.classList.add("skip");
    const badge = card.querySelector(".keep-badge, .delete-badge");
    badge.className = "badge bg-secondary keep-badge";
    badge.textContent = "Skip";
    card.querySelector(".delete-checkbox").checked = false;
  });
  updateDeleteCount();
}

function updateDeleteCount() {
  const checked = document.querySelectorAll(".delete-checkbox:checked").length;
  const label = document.getElementById("delete-count-label");
  if (label) {
    label.textContent = `${checked} photo(s) selected for deletion`;
  }
}

// Initialize count on page load
document.addEventListener("DOMContentLoaded", function () {
  updateDeleteCount();

  // Confirm before submitting
  const form = document.getElementById("review-form");
  if (form) {
    form.addEventListener("submit", function (e) {
      const count = document.querySelectorAll(".delete-checkbox:checked").length;
      if (count === 0) {
        e.preventDefault();
        alert("No photos selected for deletion.");
        return;
      }
      if (!confirm(`You are about to mark ${count} photo(s) for deletion. Continue?`)) {
        e.preventDefault();
      }
    });
  }

  // Mark checklist items done on results page
  document.querySelectorAll(".done-check").forEach(cb => {
    cb.addEventListener("change", function () {
      const item = this.closest(".list-group-item");
      if (this.checked) {
        item.classList.add("text-muted");
        item.style.textDecoration = "line-through";
      } else {
        item.classList.remove("text-muted");
        item.style.textDecoration = "";
      }
    });
  });
});
