// TaskFlow - Dashboard Script

// --- Utilities ---
function toPersian(num) {
    const fa = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];
    const faReal = ["۰", "۱", "۲", "۳", "۴", "۵", "۶", "۷", "۸", "۹"];
    return String(num).replace(/\d/g, (d) => faReal[d]);
}

function getCsrfToken() {
    if (window.CSRF_TOKEN) return window.CSRF_TOKEN;
    const value = "; " + document.cookie;
    const parts = value.split("; csrftoken=");
    if (parts.length === 2) return parts.pop().split(";").shift();
    return "";
}

function weeklyPlanHasTask(taskId) {
    return Boolean(document.querySelector(
        '.weekly-plan .weekly-task[data-id="' + taskId + '"]'
    ));
}

function weeklyPlanHasDate(date) {
    return Boolean(date && document.querySelector(
        '.weekly-board .weekly-day[data-date="' + date + '"]'
    ));
}

function savePendingToast(message, type) {
    if (message) {
        try {
            sessionStorage.setItem(PENDING_TOAST_KEY, JSON.stringify({
                message: message,
                type: type || "success",
                duration: 4500,
            }));
        } catch (error) {
            console.error("Could not save the notification before page reload.", error);
        }
    }
}

function reloadWithToast(message, type) {
    savePendingToast(message, type);
    window.location.reload();
}

function reloadWeeklyPlan(message, type) {
    savePendingToast(message, type);
    window.location.hash = "weekly-plan";
    window.location.reload();
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

const PRIORITY_LABELS = {
    low: "پایین",
    medium: "متوسط",
    high: "بالا",
};

const STATUS_LABELS = {
    todo: "در انتظار",
    doing: "در حال انجام",
    done: "انجام‌شده",
};

const DUE_NOTIFICATION_LABELS = {
    overdue: "از موعد گذشته",
    today: "سررسید امروز",
    tomorrow: "سررسید فردا",
    soon: "سررسید نزدیک",
};

const PENDING_TOAST_KEY = "taskflow-pending-toast";

// --- Toast Notifications ---
function showToast(message, type, duration) {
    type = type || "info";
    duration = duration || 3000;

    const container = document.getElementById("toastContainer");
    if (!container) {
        console.error("Toast container is missing; notification could not be shown.");
        return;
    }

    const icons = {
        success: "OK",
        error: "X",
        info: "i",
        warning: "!",
    };

    const toast = document.createElement("div");
    toast.className = "toast " + type;
    toast.style.setProperty("--toast-duration", duration + "ms");
    toast.setAttribute("role", type === "error" ? "alert" : "status");
    toast.setAttribute("aria-live", type === "error" ? "assertive" : "polite");

    const icon = document.createElement("span");
    icon.className = "toast-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = icons[type] || "i";

    const text = document.createElement("span");
    text.className = "toast-msg";
    text.textContent = message;

    const dismiss = document.createElement("button");
    dismiss.className = "toast-dismiss";
    dismiss.type = "button";
    dismiss.setAttribute("aria-label", "بستن پیام");
    dismiss.textContent = "×";

    const progress = document.createElement("span");
    progress.className = "toast-progress";
    progress.setAttribute("aria-hidden", "true");

    toast.append(icon, text, dismiss, progress);

    container.appendChild(toast);

    let removed = false;
    const removeToast = function () {
        if (removed) return;
        removed = true;
        toast.classList.add("removing");
        setTimeout(function () { toast.remove(); }, 350);
    };

    setTimeout(removeToast, duration);
    dismiss.addEventListener("click", removeToast);
}

function restorePendingToast() {
    let savedToast;
    try {
        savedToast = sessionStorage.getItem(PENDING_TOAST_KEY);
        if (savedToast) sessionStorage.removeItem(PENDING_TOAST_KEY);
    } catch (error) {
        console.error("Could not restore the notification after page reload.", error);
        return;
    }
    if (!savedToast) return;

    try {
        const pendingToast = JSON.parse(savedToast);
        if (
            typeof pendingToast.message === "string" &&
            ["success", "error", "info", "warning"].includes(pendingToast.type)
        ) {
            showToast(pendingToast.message, pendingToast.type, pendingToast.duration);
        }
    } catch (error) {
        console.error("The saved notification could not be read.", error);
    }
}

restorePendingToast();

// --- Live Stats ---
function updateStats() {
    const items = document.querySelectorAll(".task-item");
    const total = items.length;
    const completed = document.querySelectorAll(".task-check:checked").length;
    const remaining = total - completed;
    const progress = total ? Math.round((completed / total) * 100) : 0;

    const setText = function (id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    };

    setText("totalTasks", toPersian(total));
    setText("completedTasks", toPersian(completed));
    setText("remainingTasks", toPersian(remaining));
    setText("progressNumber", toPersian(progress) + "٪");
    setText("taskCountLabel", toPersian(total) + " وظیفه");

    const mainBar = document.getElementById("mainProgressBar");
    if (mainBar) mainBar.style.setProperty("--progress", progress + "%");

    const focusBar = document.getElementById("focusProgressBar");
    if (focusBar) focusBar.style.setProperty("--progress", progress + "%");

    const msg = document.getElementById("progressMessage");
    if (msg) {
        if (total === 0) {
            msg.textContent = "هنوز وظیفه‌ای نداری!";
        } else if (progress === 0) {
            msg.textContent = "اولین وظیفه‌ات رو تکمیل کن!";
        } else if (progress === 100) {
            msg.textContent = "همه وظایف تموم شد!";
        } else if (progress >= 50) {
            msg.textContent = "عالیه! داری پیش می‌ری";
        } else {
            msg.textContent = "ادامه بده، نزدیکی!";
        }
    }
}

// --- Helper: آپدیت progress توی DOM ---
function updateTaskProgress(item, newProgress) {
    const progressBar = item.querySelector(".task-progress-bar");
    const progressValue = item.querySelector(".task-progress-value");
    const progressWrap = item.querySelector(".task-progress");
    const editBtn = item.querySelector(".edit-btn");

    if (progressBar) progressBar.style.setProperty("--task-progress", newProgress + "%");
    if (progressValue) progressValue.textContent = toPersian(newProgress) + "٪";
    if (progressWrap) progressWrap.dataset.progress = newProgress;
    if (editBtn) editBtn.dataset.progress = newProgress;
}

// --- Helper: ساخت بلوک تاریخ سررسید ---
function buildDueDateHTML(task) {
    if (!task.due_date_display) return "";

    const dueStatus = task.due_date_status || "";
    const fullDate = task.due_date_display;

    return (
        '<span class="task-due-date" data-status="' + dueStatus + '">' +
            '<span class="due-text">' + escapeHtml(fullDate) + "</span>" +
            '<span class="due-icon">📅</span>' +
        "</span>"
    );
}

// --- Helper: ساخت بلوک برچسب‌ها ---
function buildTagsHTML(task) {
    if (!task.tags || !task.tags.length) return "";

    let html = '<div class="task-tags">';
    task.tags.forEach(function (tag) {
        html += '<span class="task-tag" style="--tag-color: ' + escapeHtml(tag.color) + ';">' + escapeHtml(tag.name) + '</span>';
    });
    html += "</div>";
    return html;
}

// --- Helper: استخراج ID برچسب‌ها از داده ---
function getTagIds(task) {
    if (!task.tags || !task.tags.length) return "";
    return task.tags.map(function (t) { return t.id; }).join(",");
}

// ═══════════════════════════════════════════════════
//  Persian Datepicker
// ═══════════════════════════════════════════════════
const DUE_DATE_FORMAT_ERROR = "تاریخ شمسی را به‌صورت سال/ماه/روز وارد کنید؛ مثلاً ۱۴۰۵/۰۷/۲۴.";
const PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹";

function normalizeDateDigits(value) {
    return value
        .replace(/[۰-۹]/g, function (digit) { return String(PERSIAN_DIGITS.indexOf(digit)); })
        .replace(/[٠-٩]/g, function (digit) { return String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)); });
}

function parsePersianDate(value) {
    const normalized = normalizeDateDigits(value.trim()).replace(/[.-]/g, "/");
    const match = normalized.match(/^(\d{4})\/(\d{1,2})\/(\d{1,2})$/);
    if (!match) return null;

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    if (month < 1 || month > 12 || day < 1 || day > 31) return null;

    const date = new persianDate([year, month, day]);
    const expected = year + "/" + String(month).padStart(2, "0") + "/" +
        String(day).padStart(2, "0");
    if (normalizeDateDigits(date.format("YYYY/MM/DD")) !== expected) return null;
    return date;
}

function gregorianDateValue(timestamp) {
    const date = new Date(timestamp);
    if (Number.isNaN(date.getTime())) return "";

    return date.getFullYear() + "-" +
        String(date.getMonth() + 1).padStart(2, "0") + "-" +
        String(date.getDate()).padStart(2, "0");
}

function clearDueDateFields(displayId, hiddenId) {
    const display = document.getElementById(displayId);
    const hidden = document.getElementById(hiddenId);
    if (display) {
        display.value = "";
        display.setCustomValidity("");
        display.removeAttribute("aria-invalid");
    }
    if (hidden) hidden.value = "";
}

function setDueDateFields(display, hidden, date) {
    if (!display || !hidden) return false;
    const timestamp = date.valueOf();
    const gregorianValue = gregorianDateValue(timestamp);
    if (!gregorianValue) return false;

    display.value = date.format("YYYY/MM/DD");
    hidden.value = gregorianValue;
    display.setCustomValidity("");
    display.removeAttribute("aria-invalid");
    return true;
}

function syncDueDateInput(displayId, hiddenId, normalizeValue) {
    const display = document.getElementById(displayId);
    const hidden = document.getElementById(hiddenId);
    if (!display || !hidden) return true;

    if (!display.value.trim()) {
        hidden.value = "";
        display.setCustomValidity("");
        display.removeAttribute("aria-invalid");
        return true;
    }

    const date = parsePersianDate(display.value);
    const gregorianValue = date ? gregorianDateValue(date.valueOf()) : "";
    if (!date || !gregorianValue) {
        hidden.value = "";
        display.setCustomValidity(DUE_DATE_FORMAT_ERROR);
        display.setAttribute("aria-invalid", "true");
        return false;
    }
    hidden.value = gregorianValue;
    if (normalizeValue) display.value = date.format("YYYY/MM/DD");
    display.setCustomValidity("");
    display.removeAttribute("aria-invalid");
    return true;
}

function initPersianDatepicker(displayId, hiddenId, initialGregorian) {
    const $display = window.jQuery ? window.jQuery("#" + displayId) : null;
    if (!$display || !$display.length || typeof $display.pDatepicker !== "function") {
        return;
    }

    if (initialGregorian) {
        try {
            const gDate = new Date(initialGregorian);
            const pDate = new persianDate(gDate);
            $display.val(pDate.format("YYYY/MM/DD"));
            document.getElementById(hiddenId).value = initialGregorian;
        } catch (e) {
            // ignore
        }
    }

    $display.pDatepicker({
        format: "YYYY/MM/DD",
        initialValue: false,
        autoClose: true,
        persianDigit: true,
        observer: true,
        responsive: true,
        navigator: {
            enabled: true,
            scroll: { enabled: true },
        },
        toolbox: {
            enabled: true,
            todayButton: {
                enabled: true,
                text: { fa: "امروز", en: "Today" },
            },
        },
        altField: "#" + hiddenId,
        altFormat: "YYYY-MM-DD",
        onSelect: function (unix) {
            const hidden = document.getElementById(hiddenId);
            const display = document.getElementById(displayId);
            const value = gregorianDateValue(unix);
            if (hidden) hidden.value = value;
            if (display) {
                display.setCustomValidity("");
                display.removeAttribute("aria-invalid");
            }
        },
    });
}

initPersianDatepicker("dueDateDisplay", "dueDateValue", "");
initPersianDatepicker("editDueDateDisplay", "editDueDateValue", "");

["dueDateDisplay", "editDueDateDisplay"].forEach(function (displayId) {
    const display = document.getElementById(displayId);
    if (!display) return;
    const hiddenId = displayId === "dueDateDisplay" ? "dueDateValue" : "editDueDateValue";

    display.addEventListener("input", function () {
        syncDueDateInput(displayId, hiddenId, false);
    });
    display.addEventListener("blur", function () {
        syncDueDateInput(displayId, hiddenId, true);
    });
});

document.addEventListener("click", function (event) {
    const button = event.target.closest("[data-date-shortcut]");
    if (!button) return;

    const displayId = button.dataset.dateDisplay;
    const hiddenId = button.dataset.dateHidden;
    if (button.dataset.dateShortcut === "clear") {
        clearDueDateFields(displayId, hiddenId);
        return;
    }

    const dayOffsets = { today: 0, tomorrow: 1, week: 7 };
    const offset = dayOffsets[button.dataset.dateShortcut];
    if (offset === undefined) return;

    const gregorianDate = new Date();
    gregorianDate.setHours(12, 0, 0, 0);
    gregorianDate.setDate(gregorianDate.getDate() + offset);

    const display = document.getElementById(displayId);
    const hidden = document.getElementById(hiddenId);
    if (display && hidden) {
        setDueDateFields(display, hidden, new persianDate(gregorianDate));
    }
});

// --- Checkbox + AJAX ---
document.addEventListener("change", async function (e) {
    if (!e.target.classList.contains("task-check")) return;

    const checkbox = e.target;
    const taskId = checkbox.dataset.id;
    const completed = checkbox.checked;

    const item = checkbox.closest(".task-item");
    if (item) item.classList.toggle("is-done", completed);

    if (item && completed) {
        updateTaskProgress(item, 100);
    }

    updateStats();
    refreshNotifications();

    try {
        const res = await fetch("/api/tasks/" + taskId + "/toggle/", {
            method: "POST",
            headers: {
                "X-CSRFToken": getCsrfToken(),
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ completed: completed }),
        });

        if (!res.ok) throw new Error("error");

        const data = await res.json();
        if (weeklyPlanHasTask(taskId)) {
            reloadWeeklyPlan(
                completed ? "وظیفه با موفقیت تکمیل شد." : "وضعیت وظیفه به‌روزرسانی شد."
            );
            return;
        }

        if (item && data.progress !== undefined) {
            updateTaskProgress(item, data.progress);
        }

        // ─── اگه status عوض شد، تسک رو به ستون درست ببر ───
        if (data.status && item) {
            const currentColumn = item.closest(".kanban-list");
            const targetColumn = document.getElementById(
                "list" + capitalize(data.status)
            );

            if (targetColumn && currentColumn !== targetColumn) {
                item.remove();
                targetColumn.prepend(item);
                updateKanbanCounts();
            }
        }

        updateStats();
        refreshNotifications();
        showToast(
            completed ? "وظیفه با موفقیت تکمیل شد." : "وظیفه به فهرست کارهای باز برگشت.",
            "success"
        );
    } catch (err) {
        checkbox.checked = !completed;
        if (item) item.classList.toggle("is-done", !completed);
        updateStats();
        refreshNotifications();
        showToast("یه مشکلی پیش اومد، دوباره امتحان کن.", "error");
    }
});

// --- Search ---
const searchInput = document.getElementById("taskSearch");
if (searchInput) {
    searchInput.addEventListener("input", function (e) {
        const q = e.target.value.trim().toLowerCase();
        document.querySelectorAll(".task-item").forEach(function (item) {
            const titleEl = item.querySelector(".task-title");
            const title = titleEl ? titleEl.textContent.toLowerCase() : "";
            item.style.display = title.includes(q) ? "" : "none";
        });
        document.querySelectorAll(".weekly-task").forEach(function (task) {
            const title = task.querySelector(".weekly-task-title");
            task.style.display = title && title.textContent.toLowerCase().includes(q) ? "" : "none";
        });
    });
}

// --- Add Modal ---
const taskModal = document.getElementById("taskModal");
const openTaskBtn = document.getElementById("openTaskModal");
const closeTaskBtn = document.getElementById("closeTaskModal");
const cancelTaskBtn = document.getElementById("cancelTaskModal");
const taskForm = document.getElementById("taskForm");

function openModal(modalEl) {
    if (!modalEl) return;
    modalEl.classList.add("open");
    setTimeout(function () {
        const input = modalEl.querySelector('input:not([type="hidden"])');
        if (input) input.focus();
    }, 100);
}

function closeModal(modalEl) {
    if (!modalEl) return;
    modalEl.classList.remove("open");
}

if (openTaskBtn) {
    openTaskBtn.addEventListener("click", function () {
        clearDueDateFields("dueDateDisplay", "dueDateValue");

        // ─── پاک کردن چک‌باکس‌های برچسب ───
        const picker = document.getElementById("taskTagsPicker");
        if (picker) {
            picker.querySelectorAll('input[name="tag_ids"]').forEach(function (cb) {
                cb.checked = false;
            });
        }

        openModal(taskModal);
    });
}
if (closeTaskBtn) closeTaskBtn.addEventListener("click", function () {
    closeModal(taskModal);
    if (taskForm) taskForm.reset();
    clearDueDateFields("dueDateDisplay", "dueDateValue");
});
if (cancelTaskBtn) cancelTaskBtn.addEventListener("click", function () {
    closeModal(taskModal);
    if (taskForm) taskForm.reset();
    clearDueDateFields("dueDateDisplay", "dueDateValue");
});

if (taskModal) {
    taskModal.addEventListener("click", function (e) {
        if (e.target === taskModal) {
            closeModal(taskModal);
            if (taskForm) taskForm.reset();
            clearDueDateFields("dueDateDisplay", "dueDateValue");
        }
    });
}

// --- Submit Add Form ---
if (taskForm) {
    taskForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        if (!syncDueDateInput("dueDateDisplay", "dueDateValue", true)) {
            document.getElementById("dueDateDisplay").reportValidity();
            return;
        }

        const formData = new FormData(taskForm);
        const progressValue = parseInt(formData.get("progress") || "0", 10);
        const dueDateValue = document.getElementById("dueDateValue")?.value || null;

        const tagIds = Array.from(
            taskForm.querySelectorAll('input[name="tag_ids"]:checked')
        ).map(function (cb) { return parseInt(cb.value, 10); });

        const payload = {
            title: formData.get("title").trim(),
            description: formData.get("description").trim(),
            priority: formData.get("priority"),
            status: formData.get("status") || "todo",
            progress: isNaN(progressValue) ? 0 : Math.min(100, Math.max(0, progressValue)),
            due_date: dueDateValue ? dueDateValue : null,
            completed: false,
            tag_ids: tagIds,
        };

        if (!payload.title) return;

        const submitBtn = taskForm.querySelector('button[type="submit"]');
        const originalText = submitBtn ? submitBtn.textContent : "";
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = "...";
        }

        try {
            const res = await fetch("/api/tasks/create/", {
                method: "POST",
                headers: {
                    "X-CSRFToken": getCsrfToken(),
                    "Content-Type": "application/json",
                },
                body: JSON.stringify(payload),
            });

            if (!res.ok) throw new Error("error");

            const task = await res.json();
            addTaskToList(task);
            updateStats();
            updateKanbanCounts();
            closeModal(taskModal);
            taskForm.reset();
            clearDueDateFields("dueDateDisplay", "dueDateValue");

            if (weeklyPlanHasDate(task.due_date) || task.due_date_status === "overdue") {
                reloadWeeklyPlan("وظیفه با موفقیت اضافه شد.");
                return;
            }
            showToast("وظیفه با موفقیت اضافه شد", "success");
        } catch (err) {
            showToast("ساخت وظیفه ناموفق بود. دوباره امتحان کن.", "error");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        }
    });
}

// --- Add Task to DOM ---
function addTaskToList(task) {
    const status = task.status || "todo";
    const list = document.getElementById("list" + capitalize(status));
    if (!list) return;

    const taskProgress = typeof task.progress === "number" ? task.progress : 0;
    const isCompleted = task.completed ? "checked" : "";
    const dueDateHTML = buildDueDateHTML(task);
    const tagsHTML = buildTagsHTML(task);
    const tagIdsStr = getTagIds(task);

    const item = document.createElement("div");
    item.className = "task-item kanban-item";
    if (task.completed) item.classList.add("is-done");
    item.dataset.id = task.id;
    item.innerHTML =
        '<input class="task-check" type="checkbox" ' + isCompleted + ' data-id="' + task.id + '">' +
        '<div class="task-body">' +
            '<span class="task-title">' + escapeHtml(task.title) + "</span>" +
            (task.description
                ? '<span class="task-description">' + escapeHtml(task.description) + "</span>"
                : "") +
            tagsHTML +
            dueDateHTML +
            '<div class="task-progress" data-progress="' + taskProgress + '">' +
                '<div class="task-progress-track">' +
                    '<div class="task-progress-bar" style="--task-progress:' + taskProgress + '%;"></div>' +
                "</div>" +
                '<span class="task-progress-value">' + toPersian(taskProgress) + "٪</span>" +
            "</div>" +
        "</div>" +
        '<span class="priority ' + task.priority + '">' +
            (PRIORITY_LABELS[task.priority] || task.priority) +
        "</span>" +
        '<div class="task-actions">' +
            '<button class="task-btn edit-btn" type="button" ' +
                'data-id="' + task.id + '" ' +
                'data-title="' + escapeHtml(task.title) + '" ' +
                'data-description="' + escapeHtml(task.description || "") + '" ' +
                'data-priority="' + task.priority + '" ' +
                'data-status="' + status + '" ' +
                'data-progress="' + taskProgress + '" ' +
                'data-due-date="' + (task.due_date || "") + '" ' +
                'data-tags="' + tagIdsStr + '">✎</button>' +
            '<button class="task-btn delete-btn" type="button" ' +
                'data-id="' + task.id + '">✕</button>' +
        "</div>";
    list.prepend(item);

    updateKanbanCounts();
    refreshCalendar();
    refreshNotifications();
}

// --- Delete Task ---
const confirmModal = document.getElementById("confirmModal");
const confirmDeleteBtn = document.getElementById("confirmDelete");
const confirmCancelBtn = document.getElementById("confirmCancel");

let pendingDelete = null;

document.addEventListener("click", function (e) {
    const delBtn = e.target.closest(".delete-btn");
    if (!delBtn) return;

    pendingDelete = {
        id: delBtn.dataset.id,
        item: delBtn.closest(".task-item"),
        weeklyPlanAffected: weeklyPlanHasTask(delBtn.dataset.id),
    };

    openModal(confirmModal);
});

if (confirmCancelBtn) {
    confirmCancelBtn.addEventListener("click", function () {
        pendingDelete = null;
        closeModal(confirmModal);
    });
}

if (confirmModal) {
    confirmModal.addEventListener("click", function (e) {
        if (e.target === confirmModal) {
            pendingDelete = null;
            closeModal(confirmModal);
        }
    });
}

if (confirmDeleteBtn) {
    confirmDeleteBtn.addEventListener("click", async function () {
        if (!pendingDelete) return;

        const id = pendingDelete.id;
        const item = pendingDelete.item;
        closeModal(confirmModal);

        try {
            const res = await fetch("/api/tasks/" + id + "/delete/", {
                method: "DELETE",
                headers: { "X-CSRFToken": getCsrfToken() },
            });

            if (!res.ok) throw new Error("error");

            if (pendingDelete.weeklyPlanAffected) {
                reloadWeeklyPlan("وظیفه با موفقیت حذف شد.");
                return;
            }

            if (item) item.classList.add("removing");
            setTimeout(function () {
                if (item) item.remove();
                updateStats();
                updateKanbanCounts();
                refreshCalendar();
                refreshNotifications();
            }, 400);

            showToast("وظیفه حذف شد", "success");
        } catch (err) {
            showToast("حذف ناموفق بود. دوباره امتحان کن.", "error");
        } finally {
            pendingDelete = null;
        }
    });
}

// --- Edit Modal ---
const editModal = document.getElementById("editModal");
const closeEditBtn = document.getElementById("closeEditModal");
const cancelEditBtn = document.getElementById("cancelEditModal");
const editForm = document.getElementById("editForm");
let editingFromWeeklyPlan = false;

if (closeEditBtn) closeEditBtn.addEventListener("click", function () { closeModal(editModal); });
if (cancelEditBtn) cancelEditBtn.addEventListener("click", function () { closeModal(editModal); });

if (editModal) {
    editModal.addEventListener("click", function (e) {
        if (e.target === editModal) closeModal(editModal);
    });
}

document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    [taskModal, editModal, confirmModal].forEach(function (m) {
        if (m && m.classList.contains("open")) closeModal(m);
    });
    setNotificationsOpen(false);
    pendingDelete = null;
});

document.addEventListener("click", function (e) {
    const editBtn = e.target.closest(".edit-btn");
    if (!editBtn) return;
    if (!editForm) return;
    editingFromWeeklyPlan = Boolean(editBtn.closest(".weekly-plan"));

    editForm.task_id.value = editBtn.dataset.id;
    editForm.title.value = editBtn.dataset.title;
    editForm.description.value = editBtn.dataset.description || "";
    editForm.priority.value = editBtn.dataset.priority;
    editForm.progress.value = editBtn.dataset.progress || "0";
    if (editForm.status) {
        editForm.status.value = editBtn.dataset.status || "todo";
    }

    const gregorianDate = editBtn.dataset.dueDate || "";
    const editDisplay = document.getElementById("editDueDateDisplay");
    const editHidden = document.getElementById("editDueDateValue");

    if (editHidden) editHidden.value = gregorianDate;

    if (editDisplay) {
        editDisplay.setCustomValidity("");
        editDisplay.removeAttribute("aria-invalid");
        if (gregorianDate && window.persianDate) {
            try {
                const pDate = new persianDate(new Date(gregorianDate));
                editDisplay.value = pDate.format("YYYY/MM/DD");
            } catch (err) {
                editDisplay.value = "";
            }
        } else {
            editDisplay.value = "";
        }
    }

    // ─── پر کردن چک‌باکس‌های برچسب ───
    const selectedTagIds = (editBtn.dataset.tags || "")
        .split(",")
        .map(function (s) { return s.trim(); })
        .filter(Boolean)
        .map(function (s) { return parseInt(s, 10); });

    const editTagsPicker = document.getElementById("editTagsPicker");
    if (editTagsPicker) {
        editTagsPicker.querySelectorAll('input[name="tag_ids"]').forEach(function (cb) {
            cb.checked = selectedTagIds.indexOf(parseInt(cb.value, 10)) !== -1;
        });
    }

    openModal(editModal);
});

// --- Submit Edit Form ---
if (editForm) {
    editForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        if (!syncDueDateInput("editDueDateDisplay", "editDueDateValue", true)) {
            document.getElementById("editDueDateDisplay").reportValidity();
            return;
        }

        const taskId = editForm.task_id.value;
        const progressValue = parseInt(editForm.progress.value || "0", 10);
        const dueDateValue = document.getElementById("editDueDateValue")?.value || null;

        const tagIds = Array.from(
            editForm.querySelectorAll('input[name="tag_ids"]:checked')
        ).map(function (cb) { return parseInt(cb.value, 10); });

        const payload = {
            title: editForm.title.value.trim(),
            description: editForm.description.value.trim(),
            priority: editForm.priority.value,
            status: editForm.status ? editForm.status.value : "todo",
            progress: isNaN(progressValue) ? 0 : Math.min(100, Math.max(0, progressValue)),
            due_date: dueDateValue,
            tag_ids: tagIds,
        };

        if (!payload.title) return;

        const submitBtn = editForm.querySelector('button[type="submit"]');
        const originalText = submitBtn ? submitBtn.textContent : "";
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = "...";
        }

        try {
            const hadWeeklyPlanEntry = weeklyPlanHasTask(taskId);
            const res = await fetch("/api/tasks/" + taskId + "/update/", {
                method: "PATCH",
                headers: {
                    "X-CSRFToken": getCsrfToken(),
                    "Content-Type": "application/json",
                },
                body: JSON.stringify(payload),
            });

            if (!res.ok) throw new Error("error");

            const task = await res.json();
            if (
                editingFromWeeklyPlan ||
                hadWeeklyPlanEntry ||
                weeklyPlanHasDate(task.due_date) ||
                task.due_date_status === "overdue"
            ) {
                reloadWeeklyPlan("تغییرات وظیفه با موفقیت ذخیره شد.");
                return;
            }
            updateTaskInDOM(task);

            // ─── جابجایی توی ستون کانبان اگه status عوض شده ───
            const item = document.querySelector('.task-item[data-id="' + taskId + '"]');
            if (item) {
                const currentColumn = item.closest(".kanban-list");
                const targetColumn = document.getElementById(
                    "list" + capitalize(task.status)
                );
                if (targetColumn && currentColumn !== targetColumn) {
                    item.remove();
                    targetColumn.prepend(item);
                }
            }

            updateStats();
            updateKanbanCounts();
            closeModal(editModal);
            showToast("تغییرات ذخیره شد", "success");
        } catch (err) {
            showToast("ویرایش ناموفق بود. دوباره امتحان کن.", "error");
        } finally {
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = originalText;
            }
        }
    });
}

// --- Update Task in DOM ---
function updateTaskInDOM(task) {
    const item = document.querySelector('.task-item[data-id="' + task.id + '"]');
    if (!item) return;

    const titleEl = item.querySelector(".task-title");
    if (titleEl) titleEl.textContent = task.title;

    let descEl = item.querySelector(".task-description");
    let body = item.querySelector(".task-body");

    if (task.description) {
        if (!descEl) {
            descEl = document.createElement("span");
            descEl.className = "task-description";
            if (body) {
                body.insertBefore(descEl, item.querySelector(".task-tags") || item.querySelector(".task-progress"));
            }
        }
        descEl.textContent = task.description;
    } else if (descEl) {
        descEl.remove();
    }

    // ─── آپدیت برچسب‌ها ───
    let tagsEl = item.querySelector(".task-tags");
    if (task.tags && task.tags.length) {
        let tagsHtml = "";
        task.tags.forEach(function (tag) {
            tagsHtml += '<span class="task-tag" style="--tag-color: ' + escapeHtml(tag.color) + ';">' + escapeHtml(tag.name) + '</span>';
        });
        if (!tagsEl) {
            tagsEl = document.createElement("div");
            tagsEl.className = "task-tags";
            if (body) {
                const descEl2 = item.querySelector(".task-description");
                if (descEl2) {
                    descEl2.after(tagsEl);
                } else {
                    body.insertBefore(tagsEl, body.firstChild ? body.firstChild.nextSibling : null);
                }
            }
        }
        tagsEl.innerHTML = tagsHtml;
    } else if (tagsEl) {
        tagsEl.remove();
    }

    let dueEl = item.querySelector(".task-due-date");
    const progressWrap = item.querySelector(".task-progress");

    if (task.due_date_display && body && progressWrap) {
        if (!dueEl) {
            dueEl = document.createElement("span");
            dueEl.className = "task-due-date";
            dueEl.innerHTML =
                '<span class="due-text"></span>' +
                '<span class="due-icon">📅</span>';
            body.insertBefore(dueEl, progressWrap);
        }
        dueEl.dataset.status = task.due_date_status || "";
        const dueTextEl = dueEl.querySelector(".due-text");
        if (dueTextEl) dueTextEl.textContent = task.due_date_display;
    } else if (dueEl) {
        dueEl.remove();
    }

    const taskProgress = typeof task.progress === "number" ? task.progress : 0;
    updateTaskProgress(item, taskProgress);

    const checkbox = item.querySelector(".task-check");
    if (checkbox) {
        checkbox.checked = task.completed;
        item.classList.toggle("is-done", task.completed);
    }

    const priorityEl = item.querySelector(".priority");
    if (priorityEl) {
        priorityEl.className = "priority " + task.priority;
        priorityEl.textContent = PRIORITY_LABELS[task.priority] || task.priority;
    }

    const editBtn = item.querySelector(".edit-btn");
    if (editBtn) {
        editBtn.dataset.title = task.title;
        editBtn.dataset.description = task.description || "";
        editBtn.dataset.priority = task.priority;
        editBtn.dataset.status = task.status || "todo";
        editBtn.dataset.progress = taskProgress;
        editBtn.dataset.dueDate = task.due_date || "";
        editBtn.dataset.tags = getTagIds(task);
    }

    item.classList.add("updating");
    setTimeout(function () { item.classList.remove("updating"); }, 800);
    refreshCalendar();
    refreshNotifications();
}

// --- Calendar agenda ---
function refreshCalendar() {
    const calendar = document.querySelector(".calendar-grid");
    const selectedLabel = document.getElementById("calendarSelectedLabel");
    const taskList = document.getElementById("calendarTasks");
    if (!calendar || !selectedLabel || !taskList) return;

    const dueTasks = Array.from(document.querySelectorAll(".task-item")).map(function (item) {
        const editButton = item.querySelector(".edit-btn");
        const title = item.querySelector(".task-title");
        return {
            date: editButton ? editButton.dataset.dueDate : "",
            title: title ? title.textContent : "",
        };
    }).filter(function (task) { return Boolean(task.date); });

    calendar.querySelectorAll(".calendar-day[data-date]").forEach(function (day) {
        const dayTasks = dueTasks.filter(function (task) { return task.date === day.dataset.date; });
        const hasTasks = dayTasks.length > 0;
        day.classList.toggle("has-tasks", hasTasks);
        let countBadge = day.querySelector(".calendar-day-task-count");
        if (hasTasks) {
            if (!countBadge) {
                countBadge = document.createElement("span");
                countBadge.className = "calendar-day-task-count";
                countBadge.setAttribute("aria-hidden", "true");
                day.appendChild(countBadge);
            }
            countBadge.textContent = toPersian(dayTasks.length);
            const titles = dayTasks.map(function (task) { return task.title.trim(); }).filter(Boolean);
            day.setAttribute(
                "aria-label",
                day.dataset.date + " - " + toPersian(dayTasks.length) + " وظیفه: " + titles.join("، ")
            );
            day.setAttribute("title", titles.join("، "));
        } else {
            if (countBadge) countBadge.remove();
            day.setAttribute("aria-label", day.dataset.date);
            day.removeAttribute("title");
        }
    });

    const selectedDate = selectedLabel.dataset.date;
    const selectedDay = calendar.querySelector(
        '.calendar-day[data-date="' + selectedDate + '"]'
    );
    const monthLabel = document.getElementById("calendarMonthLabel");
    selectedLabel.textContent = selectedDay
        ? toPersian(selectedDay.querySelector(".calendar-day-number").textContent.trim()) +
            " " + (monthLabel ? monthLabel.textContent : "")
        : "وظایف روز انتخاب‌شده";

    taskList.replaceChildren();
    const selectedTasks = dueTasks.filter(function (task) {
        return task.date === selectedDate;
    });
    if (!selectedTasks.length) {
        const empty = document.createElement("li");
        empty.className = "muted";
        empty.textContent = "برای این روز وظیفه‌ای ثبت نشده.";
        taskList.appendChild(empty);
        return;
    }

    selectedTasks.forEach(function (task) {
        const entry = document.createElement("li");
        entry.textContent = task.title;
        taskList.appendChild(entry);
    });
}

// --- Due-date notifications ---
const notificationButton = document.getElementById("notificationButton");
const notificationPanel = document.getElementById("notificationPanel");
const notificationCount = document.getElementById("notificationCount");
const notificationList = document.getElementById("notificationList");
const closeNotificationsButton = document.getElementById("closeNotifications");

function refreshNotifications() {
    if (!notificationCount || !notificationList) return;

    const notifications = Array.from(document.querySelectorAll(".task-item")).map(function (item) {
        const dueDate = item.querySelector(".task-due-date");
        const title = item.querySelector(".task-title");
        const checkbox = item.querySelector(".task-check");
        const status = dueDate ? dueDate.dataset.status : "";
        if (!dueDate || !DUE_NOTIFICATION_LABELS[status] || (checkbox && checkbox.checked)) {
            return null;
        }

        return {
            id: item.dataset.id,
            title: title ? title.textContent.trim() : "وظیفه",
            dueDate: dueDate.querySelector(".due-text")
                ? dueDate.querySelector(".due-text").textContent.trim()
                : "",
            status: status,
        };
    }).filter(Boolean);

    notificationCount.textContent = toPersian(notifications.length);
    notificationCount.hidden = notifications.length === 0;
    notificationList.replaceChildren();

    if (!notifications.length) {
        const empty = document.createElement("li");
        empty.className = "notification-empty";
        empty.textContent = "فعلاً وظیفه‌ی سررسیددار فوری نداری.";
        notificationList.appendChild(empty);
        return;
    }

    notifications.forEach(function (notification) {
        const entry = document.createElement("li");
        const link = document.createElement("button");
        link.type = "button";
        link.className = "notification-entry";
        link.dataset.taskId = notification.id;
        link.dataset.dueStatus = notification.status;

        const title = document.createElement("strong");
        title.textContent = notification.title;
        const detail = document.createElement("span");
        detail.textContent = DUE_NOTIFICATION_LABELS[notification.status] +
            (notification.dueDate ? " · " + notification.dueDate : "");

        link.append(title, detail);
        entry.appendChild(link);
        notificationList.appendChild(entry);
    });
}

function setNotificationsOpen(isOpen) {
    if (!notificationButton || !notificationPanel) return;
    notificationPanel.hidden = !isOpen;
    notificationButton.setAttribute("aria-expanded", String(isOpen));
}

if (notificationButton && notificationPanel) {
    notificationButton.addEventListener("click", function () {
        setNotificationsOpen(notificationPanel.hidden);
    });
}

if (closeNotificationsButton) {
    closeNotificationsButton.addEventListener("click", function () {
        setNotificationsOpen(false);
        notificationButton.focus();
    });
}

document.addEventListener("click", function (event) {
    if (
        notificationPanel &&
        !notificationPanel.hidden &&
        !event.target.closest(".notification-control")
    ) {
        setNotificationsOpen(false);
    }

    const notification = event.target.closest(".notification-entry");
    if (!notification) return;

    const task = document.querySelector(
        '.task-item[data-id="' + notification.dataset.taskId + '"]'
    );
    setNotificationsOpen(false);
    if (task) {
        task.style.display = "";
        task.scrollIntoView({ behavior: "smooth", block: "center" });
        task.classList.add("notification-highlight");
        setTimeout(function () {
            task.classList.remove("notification-highlight");
        }, 1400);
    }
});

const topbarSettingsButton = document.getElementById("topbarSettingsButton");
if (topbarSettingsButton) {
    topbarSettingsButton.addEventListener("click", function () {
        const settings = document.getElementById("settings");
        if (!settings) return;
        settings.scrollIntoView({ behavior: "smooth", block: "center" });
        settings.classList.add("settings-highlight");
        setTimeout(function () {
            settings.classList.remove("settings-highlight");
        }, 1400);
    });
}

document.addEventListener("click", function (event) {
    const day = event.target.closest(".calendar-day[data-date]");
    if (!day) return;

    const selectedLabel = document.getElementById("calendarSelectedLabel");
    if (!selectedLabel) return;

    document.querySelectorAll(".calendar-day.selected").forEach(function (selected) {
        selected.classList.remove("selected");
    });
    day.classList.add("selected");
    selectedLabel.dataset.date = day.dataset.date;
    refreshCalendar();
});

// --- Theme preference ---
const themeToggle = document.getElementById("themeToggle");
const themeToggleIcon = document.getElementById("themeToggleIcon");
const themeToggleLabel = document.getElementById("themeToggleLabel");
const topbarThemeToggle = document.getElementById("topbarThemeToggle");
const topbarThemeIcon = document.getElementById("topbarThemeIcon");
const themeColorMeta = document.querySelector('meta[name="theme-color"]');

function applyTheme(theme, persist) {
    const normalizedTheme = theme === "dark" ? "dark" : "light";
    const nextTheme = normalizedTheme === "light" ? "dark" : "light";
    const nextThemeLabel = nextTheme === "light" ? "روشن" : "تاریک";
    document.documentElement.dataset.theme = normalizedTheme;
    if (themeColorMeta) {
        themeColorMeta.content = normalizedTheme === "light" ? "#f4f6ff" : "#070b1b";
    }
    if (themeToggle) {
        themeToggle.setAttribute("aria-pressed", String(normalizedTheme === "dark"));
    }
    if (themeToggleIcon) {
        themeToggleIcon.textContent = nextTheme === "light" ? "☀" : "☾";
    }
    if (themeToggleLabel) {
        themeToggleLabel.textContent = "تغییر به تم " + nextThemeLabel;
    }
    if (topbarThemeToggle) {
        topbarThemeToggle.setAttribute("aria-label", "تغییر تم به " + nextThemeLabel);
        topbarThemeToggle.setAttribute("title", "تغییر تم به " + nextThemeLabel);
    }
    if (topbarThemeIcon) {
        topbarThemeIcon.textContent = nextTheme === "light" ? "☀" : "☾";
    }

    if (persist) {
        try {
            localStorage.setItem("taskflow-theme", normalizedTheme);
        } catch (error) {
            showToast("تم تغییر کرد، اما ذخیره‌سازی در این مرورگر در دسترس نیست.", "warning");
        }
    }
}

applyTheme(document.documentElement.dataset.theme, false);
if (themeToggle) {
    themeToggle.addEventListener("click", function () {
        const nextTheme = document.documentElement.dataset.theme === "light" ? "dark" : "light";
        applyTheme(nextTheme, true);
    });
}
if (topbarThemeToggle) {
    topbarThemeToggle.addEventListener("click", function () {
        const nextTheme = document.documentElement.dataset.theme === "light" ? "dark" : "light";
        applyTheme(nextTheme, true);
    });
}

// --- Tag management ---
const tagForm = document.getElementById("tagForm");
const managedTags = document.getElementById("managedTags");

function addTagToPicker(picker, tag) {
    if (!picker) return;
    const emptyMessage = picker.querySelector(".muted");
    if (emptyMessage) emptyMessage.remove();

    const label = document.createElement("label");
    label.className = "tag-checkbox";
    label.style.setProperty("--tag-color", tag.color);

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "tag_ids";
    checkbox.value = tag.id;

    const name = document.createElement("span");
    name.textContent = tag.name;
    label.append(checkbox, name);
    picker.appendChild(label);
}

if (tagForm) {
    tagForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const submitButton = tagForm.querySelector('button[type="submit"]');
        const nameInput = tagForm.elements.namedItem("name");
        const colorInput = tagForm.elements.namedItem("color");
        const originalText = submitButton ? submitButton.textContent : "";
        if (submitButton) {
            submitButton.disabled = true;
            submitButton.textContent = "...";
        }

        try {
            const response = await fetch("/api/tags/", {
                method: "POST",
                headers: {
                    "X-CSRFToken": getCsrfToken(),
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    name: nameInput.value.trim(),
                    color: colorInput.value,
                }),
            });
            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.error || "ساخت برچسب ناموفق بود.");
            }

            const emptyMessage = document.getElementById("emptyTagsMessage");
            if (emptyMessage) emptyMessage.remove();

            const tag = document.createElement("div");
            tag.className = "managed-tag";
            tag.dataset.tagId = result.id;

            const tagName = document.createElement("span");
            tagName.className = "task-tag";
            tagName.style.setProperty("--tag-color", result.color);
            tagName.textContent = result.name;

            const deleteButton = document.createElement("button");
            deleteButton.type = "button";
            deleteButton.className = "managed-tag-delete";
            deleteButton.dataset.tagId = result.id;
            deleteButton.setAttribute("aria-label", "حذف برچسب " + result.name);
            deleteButton.textContent = "✕";
            tag.append(tagName, deleteButton);
            managedTags.appendChild(tag);

            addTagToPicker(document.getElementById("taskTagsPicker"), result);
            addTagToPicker(document.getElementById("editTagsPicker"), result);
            tagForm.reset();
            colorInput.value = "#795cff";
            showToast("برچسب اضافه شد.", "success");
        } catch (error) {
            showToast(error.message || "ساخت برچسب ناموفق بود.", "error");
        } finally {
            if (submitButton) {
                submitButton.disabled = false;
                submitButton.textContent = originalText;
            }
        }
    });
}

document.addEventListener("click", async function (event) {
    const deleteButton = event.target.closest(".managed-tag-delete");
    if (!deleteButton) return;
    if (!window.confirm("این برچسب از وظایف مرتبط هم حذف می‌شود. ادامه می‌دهی؟")) return;

    try {
        const response = await fetch(
            "/api/tags/" + deleteButton.dataset.tagId + "/delete/",
            {
                method: "DELETE",
                headers: { "X-CSRFToken": getCsrfToken() },
            }
        );
        if (!response.ok) throw new Error("حذف برچسب ناموفق بود.");
        reloadWithToast("برچسب با موفقیت حذف شد.");
    } catch (error) {
        showToast(error.message || "حذف برچسب ناموفق بود.", "error");
    }
});

// ═══════════════════════════════════════════════════
//  Kanban Board — Drag & Drop با SortableJS
// ═══════════════════════════════════════════════════
function capitalize(s) {
    return s.charAt(0).toUpperCase() + s.slice(1);
}

function updateKanbanCounts() {
    const statuses = ["todo", "doing", "done"];
    const countMap = {
        todo: "countTodo",
        doing: "countDoing",
        done: "countDone",
    };

    statuses.forEach(function (status) {
        const list = document.getElementById("list" + capitalize(status));
        const countEl = document.getElementById(countMap[status]);
        if (list && countEl) {
            countEl.textContent = toPersian(list.children.length);
        }
    });
}

function initKanban() {
    if (typeof Sortable === "undefined") {
        console.warn("SortableJS لود نشده.");
        return;
    }

    const columns = document.querySelectorAll(".kanban-list");

    columns.forEach(function (column) {
        new Sortable(column, {
            group: "kanban",
            animation: 200,
            easing: "cubic-bezier(.2, .8, .2, 1)",
            ghostClass: "kanban-ghost",
            dragClass: "kanban-drag",
            chosenClass: "kanban-chosen",
            filter: ".task-check, .task-actions, button, input",
            preventOnFilter: false,
            onEnd: async function (evt) {
                const taskId = evt.item.dataset.id;
                const newStatus = evt.to.dataset.status;
                const oldStatus = evt.from.dataset.status;

                if (newStatus === oldStatus) {
                    updateKanbanCounts();
                    return;
                }

                updateKanbanCounts();

                evt.item.classList.add("kanban-moved");
                setTimeout(function () {
                    evt.item.classList.remove("kanban-moved");
                }, 800);

                try {
                    const res = await fetch("/api/tasks/" + taskId + "/update/", {
                        method: "PATCH",
                        headers: {
                            "X-CSRFToken": getCsrfToken(),
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({ status: newStatus }),
                    });

                    if (!res.ok) throw new Error("error");

                    const task = await res.json();
                    if (weeklyPlanHasTask(taskId)) {
                        reloadWeeklyPlan(
                            "وظیفه به «" + STATUS_LABELS[newStatus] + "» منتقل شد."
                        );
                        return;
                    }

                    // آپدیت DOM
                    const editBtn = evt.item.querySelector(".edit-btn");
                    if (editBtn) {
                        editBtn.dataset.status = task.status;
                        editBtn.dataset.progress = task.progress;
                    }

                    const checkbox = evt.item.querySelector(".task-check");
                    if (checkbox) checkbox.checked = task.completed;

                    updateTaskProgress(evt.item, task.progress);
                    updateStats();

                    showToast(
                        "وظیفه به «" + STATUS_LABELS[newStatus] + "» منتقل شد",
                        "success"
                    );
                } catch (err) {
                    evt.from.appendChild(evt.item);
                    updateKanbanCounts();
                    showToast("جابجایی ناموفق بود. دوباره امتحان کن.", "error");
                }
            },
        });
    });

    updateKanbanCounts();
}

// --- Init ---
updateStats();
initKanban();
refreshCalendar();
refreshNotifications();