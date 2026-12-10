/* ---------------- batch.js - Batch page ---------------- */
(function () {
    "use strict";

    /* ---------------- 1. Settings and page elements ---------------- */

    var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    var OK_HEADER_FIELDS = [
        ["vendor_name", "Supplier"],
        ["supplier_ntn", "NTN"],
        ["po_number", "PO No"],
        ["subtotal", "Value excl. Tax"]
    ];
    var OK_LINE_FIELDS = [
        ["grn_number", "GRN No"],
        ["description", "Description"],
        ["quantity", "Qty"],
        ["rate", "Rate"],
        ["amount", "Value excl. Tax"]
    ];
    var FILTERS = [
        ["all", "All"],
        ["needs_review", "Needs review"],
        ["draft", "Draft"],
        ["ok", "OK"],
        ["posted", "Posted"]
    ];

    function byId(id) {
        return document.getElementById(id);
    }

    var root = byId("batch-root");
    var documentId = root.getAttribute("data-document-id");
    var titleText = byId("batch-title");
    var metaText = byId("batch-meta");
    var message = byId("batch-message");
    var toolbar = byId("batch-toolbar");
    var searchInput = byId("batch-search");
    var filterBox = byId("batch-filters");
    var countText = byId("batch-count");
    var cards = byId("batch-cards");
    var empty = byId("batch-empty");
    var emptyTitle = byId("batch-empty-title");
    var emptyText = byId("batch-empty-text");
    var toggleAllButton = byId("batch-toggle-all");
    var toggleAllLabel = byId("batch-toggle-all-label");
    var postAllButton = byId("batch-post-all");
    var postAllLabel = byId("batch-post-all-label");

    var state = {
        document: null,
        invoices: [],
        filter: "all",
        collapsed: {},
        posting: false
    };

    /* ---------------- 2. Small helpers ---------------- */

    function toNumber(text) {
        var number = Number(String(text || "").replace(/,/g, ""));
        if (isNaN(number)) {
            return 0;
        }
        return number;
    }

    function money(number) {
        return number.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function withCommas(text) {
        if (text === "" || text === null || text === undefined) {
            return "";
        }
        var pieces = String(text).split(".");
        var whole = pieces[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        if (pieces.length > 1) {
            return whole + "." + pieces[1];
        }
        return whole;
    }

    function niceDate(text) {
        var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(text || "");
        if (!match) {
            return text || "";
        }
        return match[3] + "-" + MONTHS[Number(match[2]) - 1] + "-" + match[1];
    }

    function isEmpty(value) {
        if (value === null || value === undefined) {
            return true;
        }
        return String(value).trim() === "";
    }

    function linesOf(invoice) {
        return invoice.line_items || [];
    }

    function invoiceValue(invoice) {
        var total = 0;
        linesOf(invoice).forEach(function (line) {
            total += toNumber(line.amount);
        });
        return total;
    }

    function grnNumbers(invoice) {
        var numbers = [];
        linesOf(invoice).forEach(function (line) {
            var grn = String(line.grn_number || "").trim();
            if (grn && numbers.indexOf(grn) === -1) {
                numbers.push(grn);
            }
        });
        return numbers.join(", ");
    }

    function invoiceUrl(invoice) {
        return App.url("/review/" + encodeURIComponent(documentId) + "#page=" + invoice.page);
    }

    function statusOf(invoice) {
        return invoice.status || "needs_review";
    }

    function cardStatus(invoice) {
        var status = statusOf(invoice);
        if (status === "posted") {
            return "posted";
        }
        if (missingFields(invoice).length === 0) {
            return "ok";
        }
        if (status === "saved") {
            return "needs_review";
        }
        return status;
    }

    /* ---------------- 3. Load the batch ---------------- */

    async function loadBatch() {
        try {
            state.document = await App.apiRequest("/api/documents/" + encodeURIComponent(documentId));
        } catch (error) {
            titleText.textContent = "Batch not found";
            App.showMessage(message, "error", error.message);
            return;
        }
        renderHead();
        await loadInvoices();
    }

    async function loadInvoices() {
        var data;
        try {
            data = await App.apiRequest("/api/documents/" + encodeURIComponent(documentId) + "/invoice-data");
        } catch (error) {
            App.showMessage(message, "error", error.message);
            return;
        }
        state.invoices = data.invoices || [];
        state.invoices.forEach(function (invoice) {
            if (state.collapsed[invoice.page] === undefined) {
                state.collapsed[invoice.page] = true;
            }
        });
        renderFilters();
        toolbar.hidden = state.invoices.length === 0;
        renderCards();
        updatePostAllButton();
    }

    /* ---------------- 4. Head ---------------- */

    function renderHead() {
        var item = state.document;
        titleText.textContent = item.original_filename;
        document.title = item.original_filename + " | " + document.title.split(" | ").pop();
        var pages = item.page_count === 1 ? "1 page" : item.page_count + " pages";
        metaText.textContent = pages + " · Uploaded " + App.formatDateTime(item.creation_date) + " · " + documentId;
    }

    /* ---------------- 5. Filter and search ---------------- */

    function renderFilters() {
        filterBox.textContent = "";
        FILTERS.forEach(function (filter) {
            var count = 0;
            state.invoices.forEach(function (invoice) {
                if (filter[0] === "all" || cardStatus(invoice) === filter[0]) {
                    count += 1;
                }
            });
            if (count === 0 && filter[0] !== "all") {
                return;
            }
            var button = App.el("button", "batch-filter");
            button.type = "button";
            button.setAttribute("data-filter", filter[0]);
            button.setAttribute("aria-pressed", filter[0] === state.filter ? "true" : "false");
            button.appendChild(App.el("span", null, filter[1]));
            button.appendChild(App.el("span", "batch-filter__count", String(count)));
            filterBox.appendChild(button);
        });
    }

    function matchesSearch(invoice, query) {
        if (!query) {
            return true;
        }
        var values = invoice.values || {};
        var words = [values.vendor_name, values.supplier_ntn, values.invoice_number, values.po_number];
        linesOf(invoice).forEach(function (line) {
            words.push(line.po_number, line.grn_number, line.description);
        });
        return words.join(" ").toLowerCase().indexOf(query) !== -1;
    }

    function visibleInvoices() {
        var query = searchInput.value.trim().toLowerCase();
        var list = [];
        state.invoices.forEach(function (invoice) {
            var statusOk = state.filter === "all" || cardStatus(invoice) === state.filter;
            if (statusOk && matchesSearch(invoice, query)) {
                list.push(invoice);
            }
        });
        return list;
    }

    /* ---------------- 6. Invoice cards ---------------- */

    function renderCards() {
        var list = visibleInvoices();
        cards.textContent = "";
        list.forEach(function (invoice, index) {
            cards.appendChild(createInvoiceCard(invoice, index));
        });

        var total = state.invoices.length;
        countText.textContent = list.length === total
            ? total + (total === 1 ? " invoice" : " invoices")
            : list.length + " of " + total + " invoices";

        empty.hidden = list.length !== 0;
        updateToggleAll(list);
        if (total === 0) {
            emptyTitle.textContent = "No invoices yet";
            emptyText.textContent = "No invoices were read from this PDF.";
        } else if (list.length === 0) {
            emptyTitle.textContent = "No matching invoices";
            emptyText.textContent = "Try another search or status.";
        }
    }

    function createInvoiceCard(invoice, index) {
        var values = invoice.values || {};
        var collapsed = state.collapsed[invoice.page] === true;
        var card = App.el("article", "card batch-card");
        card.style.animationDelay = Math.min(index * 40, 400) + "ms";
        card.setAttribute("data-page", String(invoice.page));
        if (isComplete(invoice)) {
            card.classList.add("is-complete");
        } else {
            card.classList.add("is-missing");
        }
        if (statusOf(invoice) !== "posted") {
            card.setAttribute("data-href", invoiceUrl(invoice));
        }
        if (collapsed) {
            card.classList.add("is-collapsed");
        }

        card.appendChild(createCardHead(invoice, values, collapsed));
        var body = App.el("div", "batch-card__body");
        body.hidden = collapsed;
        body.appendChild(createCardFacts(values));
        body.appendChild(createLinesTable(invoice, values));
        card.appendChild(body);
        return card;
    }

    function createCardHead(invoice, values, collapsed) {
        var head = App.el("div", "batch-card__head");
        head.appendChild(App.el("span", "batch-card__page", "Page " + invoice.page));

        var name = App.el("div", "batch-card__name");
        var supplier = App.el("h2", "batch-card__supplier", values.vendor_name || "Supplier not read");
        supplier.title = values.vendor_name || "";
        name.appendChild(supplier);
        name.appendChild(createHeadItem("NTN", values.supplier_ntn || "", "batch-card__item"));
        name.appendChild(createHeadItem("PO", values.po_number || "", "batch-card__item batch-card__summary"));
        name.appendChild(createHeadItem("GRN", grnNumbers(invoice), "batch-card__item batch-card__summary"));
        name.appendChild(createHeadItem("Value", money(invoiceValue(invoice)), "batch-card__item batch-card__summary"));
        head.appendChild(name);

        if (problemText(invoice) !== "") {
            head.appendChild(createProblemLine(invoice));
        }
        head.appendChild(createCardBadge(invoice));
        if (cardStatus(invoice) === "ok") {
            head.appendChild(createPostButton(invoice));
        }
        head.appendChild(createToggleButton(invoice, collapsed));
        return head;
    }

    function createHeadItem(label, value, className) {
        var item = App.el("span", className);
        item.appendChild(App.el("span", "batch-card__label", label + ":"));
        item.appendChild(App.el("span", "batch-card__value", value));
        return item;
    }

    function createCardBadge(invoice) {
        var status = cardStatus(invoice);
        if (status === "ok") {
            return App.createStatusBadge("saved", "OK");
        }
        if (status === "posted") {
            return App.createStatusBadge("posted", "Posted to Validation");
        }
        return App.createStatusBadge(status);
    }

    function createCardFacts(values) {
        var facts = App.el("dl", "batch-card__facts");
        addFact(facts, "Invoice No", values.invoice_number, true);
        addFact(facts, "Invoice Date", niceDate(values.invoice_date), false);
        addFact(facts, "PO No", values.po_number, true);
        return facts;
    }

    function addFact(facts, label, value, code) {
        var item = App.el("div", "batch-fact");
        item.appendChild(App.el("dt", null, label));
        item.appendChild(App.el("dd", code ? "batch-fact__code" : null, value || ""));
        facts.appendChild(item);
    }

    function createLinesTable(invoice, values) {
        var lines = linesOf(invoice);
        if (lines.length === 0) {
            return App.el("p", "batch-card__nolines text-muted", "No line items were read for this invoice.");
        }

        var wrap = App.el("div", "batch-lines");
        var table = App.el("table", "batch-lines__table");
        var head = App.el("thead");
        var headRow = App.el("tr");
        [["#", "batch-lines__no"], ["PO No", null], ["GRN No", null], ["Description", null],
            ["Qty", "batch-lines__num"], ["Rate", "batch-lines__num"], ["Value excl. Tax", "batch-lines__num"]
        ].forEach(function (heading) {
            var th = App.el("th", heading[1], heading[0]);
            th.scope = "col";
            headRow.appendChild(th);
        });
        head.appendChild(headRow);
        table.appendChild(head);

        var body = App.el("tbody");
        lines.forEach(function (line, index) {
            var row = App.el("tr");
            row.appendChild(App.el("td", "batch-lines__no", String(index + 1)));
            row.appendChild(App.el("td", "batch-lines__code", line.po_number || values.po_number || ""));
            row.appendChild(App.el("td", "batch-lines__code", line.grn_number || ""));
            row.appendChild(App.el("td", "batch-lines__desc", line.description || ""));
            row.appendChild(App.el("td", "batch-lines__num", withCommas(line.quantity)));
            row.appendChild(App.el("td", "batch-lines__num", withCommas(line.rate)));
            row.appendChild(App.el("td", "batch-lines__num", line.amount ? money(toNumber(line.amount)) : ""));
            body.appendChild(row);
        });
        table.appendChild(body);

        var foot = App.el("tfoot");
        var footRow = App.el("tr");
        var label = App.el("td", "batch-lines__total-label", "Total");
        label.colSpan = 6;
        footRow.appendChild(label);
        footRow.appendChild(App.el("td", "batch-lines__num", money(invoiceValue(invoice))));
        foot.appendChild(footRow);
        table.appendChild(foot);

        wrap.appendChild(table);
        return wrap;
    }

    /* ---------------- 7. Missing fields ---------------- */

    function isComplete(invoice) {
        return problemText(invoice) === "";
    }

    function problemText(invoice) {
        if (statusOf(invoice) === "posted") {
            return "";
        }
        var posting = invoice.posting || {};
        if (posting.last_error) {
            return posting.last_error;
        }
        var missing = missingFields(invoice);
        if (missing.length > 0) {
            return "Missing: " + missing.join(", ");
        }
        return "";
    }

    function missingFields(invoice) {
        var values = invoice.values || {};
        var lines = linesOf(invoice);
        var missing = [];
        OK_HEADER_FIELDS.forEach(function (field) {
            if (isEmpty(values[field[0]])) {
                missing.push(field[1]);
            }
        });
        if (lines.length === 0) {
            missing.push("Line items");
        }
        OK_LINE_FIELDS.forEach(function (field) {
            var emptyLines = [];
            lines.forEach(function (line, index) {
                if (isEmpty(line[field[0]])) {
                    emptyLines.push(index + 1);
                }
            });
            if (emptyLines.length > 0 && emptyLines.length === lines.length) {
                missing.push(field[1]);
            } else if (emptyLines.length > 0) {
                missing.push(field[1] + " (line " + emptyLines.join(", ") + ")");
            }
        });
        return missing;
    }

    function createProblemLine(invoice) {
        var line = App.el("p", "batch-card__problem");
        line.title = problemText(invoice);
        line.appendChild(App.icon("alert"));
        line.appendChild(App.el("span", null, problemText(invoice)));
        return line;
    }

    /* ---------------- 8. Collapse and expand ---------------- */

    function createToggleButton(invoice, collapsed) {
        var button = App.el("button", "button button--ghost button--icon batch-card__toggle");
        button.type = "button";
        button.setAttribute("data-toggle", String(invoice.page));
        button.appendChild(App.icon("chevron-right"));
        showToggleState(button, collapsed, invoice.page);
        return button;
    }

    function showToggleState(button, collapsed, page) {
        var word = collapsed ? "Expand" : "Collapse";
        button.setAttribute("aria-expanded", collapsed ? "false" : "true");
        button.setAttribute("aria-label", word + " invoice on page " + page);
        button.title = word;
    }

    function setCardCollapsed(card, collapsed) {
        var page = card.getAttribute("data-page");
        state.collapsed[page] = collapsed;
        card.classList.toggle("is-collapsed", collapsed);
        card.querySelector(".batch-card__body").hidden = collapsed;
        showToggleState(card.querySelector("[data-toggle]"), collapsed, page);
    }

    function toggleCard(button) {
        var card = button.closest(".batch-card");
        setCardCollapsed(card, !card.classList.contains("is-collapsed"));
        updateToggleAll(visibleInvoices());
    }

    function allCollapsed(list) {
        if (list.length === 0) {
            return false;
        }
        for (var i = 0; i < list.length; i += 1) {
            if (!state.collapsed[list[i].page]) {
                return false;
            }
        }
        return true;
    }

    function updateToggleAll(list) {
        toggleAllButton.hidden = list.length === 0;
        toggleAllLabel.textContent = allCollapsed(list) ? "Expand all" : "Collapse all";
    }

    function toggleAll() {
        var collapse = !allCollapsed(visibleInvoices());
        cards.querySelectorAll(".batch-card").forEach(function (card) {
            setCardCollapsed(card, collapse);
        });
        updateToggleAll(visibleInvoices());
    }

    /* ---------------- 9. Post to Validation ---------------- */

    function createPostButton(invoice) {
        var button = App.el("button", "button button--sm button--success batch-card__post");
        button.type = "button";
        button.setAttribute("data-post", String(invoice.page));
        button.title = "Post this invoice to Validation";
        button.appendChild(App.icon("upload"));
        button.appendChild(document.createTextNode("Post to Validation"));
        button.disabled = state.posting;
        return button;
    }

    function okPages() {
        var pages = [];
        state.invoices.forEach(function (invoice) {
            if (cardStatus(invoice) === "ok") {
                pages.push(invoice.page);
            }
        });
        return pages;
    }

    function updatePostAllButton() {
        var count = okPages().length;
        postAllButton.hidden = count === 0;
        postAllButton.disabled = state.posting;
        postAllLabel.textContent = "Post all to Validation";
        postAllButton.title = count + (count === 1 ? " OK invoice" : " OK invoices") + " will be posted";
    }

    function setPosting(posting) {
        state.posting = posting;
        postAllButton.disabled = posting;
        var buttons = cards.querySelectorAll("[data-post]");
        for (var i = 0; i < buttons.length; i += 1) {
            buttons[i].disabled = posting;
        }
    }

    async function postInvoice(page) {
        return await App.apiRequest("/api/documents/" + encodeURIComponent(documentId) + "/invoice-data/post-ok", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ page: page })
        });
    }

    async function postOne(button) {
        var page = Number(button.getAttribute("data-post"));
        if (!window.confirm("Post the invoice on page " + page + " to Validation? After posting it can no longer be changed.")) {
            return;
        }
        setPosting(true);
        App.clearMessage(message);
        try {
            await postInvoice(page);
            App.toast({ type: "success", title: "Posted to Validation", message: "Invoice on page " + page + " was posted." });
        } catch (error) {
            App.showMessage(message, "error", "Page " + page + " not posted: " + error.message);
        }
        setPosting(false);
        await loadInvoices();
    }

    async function postAllOk() {
        var pages = okPages();
        if (pages.length === 0) {
            return;
        }
        if (!window.confirm(pages.length + (pages.length === 1 ? " OK invoice" : " OK invoices") +
                " will be posted to Validation. After posting they can no longer be changed. Continue?")) {
            return;
        }
        setPosting(true);
        App.clearMessage(message);
        var posted = 0;
        var failed = [];
        for (var i = 0; i < pages.length; i += 1) {
            postAllLabel.textContent = "Posting " + (i + 1) + " of " + pages.length + "...";
            try {
                await postInvoice(pages[i]);
                posted += 1;
            } catch (error) {
                failed.push("Page " + pages[i] + ": " + error.message);
            }
        }
        setPosting(false);
        if (posted > 0) {
            App.toast({ type: "success", title: "Posted to Validation", message: posted + " of " + pages.length + " invoice(s) posted." });
        }
        if (failed.length > 0) {
            App.showMessage(message, "error", "Not posted: " + failed.join(" | "));
        }
        await loadInvoices();
    }

    /* ---------------- Events ---------------- */

    searchInput.addEventListener("input", renderCards);

    filterBox.addEventListener("click", function (event) {
        var button = event.target.closest("[data-filter]");
        if (!button) {
            return;
        }
        state.filter = button.getAttribute("data-filter");
        renderFilters();
        renderCards();
    });

    toggleAllButton.addEventListener("click", toggleAll);

    postAllButton.addEventListener("click", postAllOk);

    cards.addEventListener("click", function (event) {
        var postButton = event.target.closest("[data-post]");
        if (postButton) {
            postOne(postButton);
            return;
        }
        var toggle = event.target.closest("[data-toggle]");
        if (toggle) {
            toggleCard(toggle);
            return;
        }
        var card = event.target.closest(".batch-card[data-href]");
        if (!card || event.target.closest("a, button")) {
            return;
        }
        if (window.getSelection().toString() !== "") {
            return;
        }
        window.location.href = card.getAttribute("data-href");
    });

    loadBatch();
}());
