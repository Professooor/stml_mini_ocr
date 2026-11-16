/* ==========================================================================
   review.js - Review page
   - Without a document ID: the list of documents.
   - With a document ID: the review workspace
       left : page thumbnails and the page picture (zoom, OCR text boxes)
       right: the invoice form, the line items and the OCR text
   One page = one invoice. Select a field, then click text on the page to fill it in.

   Order of this file:
     1. Settings and page elements      6. Line items
     2. Small helpers                   7. Click the page to fill a field
     3. Talking to the server           8. Save, re-read, post
     4. Document list                   9. Pages, viewer and OCR text
     5. Workspace and invoice form     10. OCR progress, divider, events
   Uses the shared helpers of base.js (window.App).
   ========================================================================== */
(function () {
    "use strict";

    /* =====================================================================
       1. Settings and page elements
       ===================================================================== */

    var POLL_INTERVAL_MS = 1500;
    var LOW_CONFIDENCE = 0.8;
    var ZOOM_STEP = 1.25;
    var ZOOM_MIN = 0.1;
    var ZOOM_MAX = 4;
    var SVG_NS = "http://www.w3.org/2000/svg";
    var DASH = "—";
    var SPLIT_MIN_LEFT = 320;
    var SPLIT_MIN_RIGHT = 420;

    var CURRENCY_SYMBOLS = {
        USD: "$", EUR: "€", GBP: "£", INR: "₹", PKR: "Rs", AED: "AED", SAR: "SAR",
        CAD: "$", AUD: "$", JPY: "¥", CNY: "¥", CHF: "CHF"
    };

    // The invoice form, in the order of the form. kind: text | code | date | amount | quantity | percent | select
    var FIELDS = {
        vendor_name: { kind: "text", label: "Supplier Name", required: true },
        supplier_ntn: { kind: "code", label: "Supplier NTN" },
        supplier_strn: { kind: "code", label: "Supplier STRN" },
        supplier_address: { kind: "text", label: "Supplier Address" },
        invoice_number: { kind: "code", label: "Invoice Number", required: true },
        invoice_date: { kind: "date", label: "Invoice Date", required: true },
        fbr_invoice_number: { kind: "code", label: "FBR Invoice Number" },
        po_number: { kind: "code", label: "PO Number" },
        gate_pass_number: { kind: "code", label: "Gate Pass Number" },
        currency: { kind: "select", label: "Currency" },
        subtotal: { kind: "amount", label: "Value excl. Tax" },
        discount: { kind: "amount", label: "Discount" },
        sales_tax_rate: { kind: "percent", label: "Sales Tax %" },
        tax: { kind: "amount", label: "Sales Tax" },
        further_tax: { kind: "amount", label: "Further Tax" },
        total_due: { kind: "amount", label: "Total incl. Tax", required: true },
        total_quantity: { kind: "quantity", label: "Total Quantity" },
        amount_in_words: { kind: "text", label: "Amount in Words" }
    };
    var FIELD_KEYS = Object.keys(FIELDS);

    // The columns of the line items table. number: typed as a number; money: shown as 1,234.50;
    // toggle: can be hidden with "Edit Columns".
    var COLUMNS = {
        description: { label: "Description", kind: "text" },
        hs_code: { label: "HS Code", kind: "code", toggle: true },
        uom: { label: "UOM", kind: "text", toggle: true },
        quantity: { label: "Quantity", kind: "quantity", number: true, toggle: true },
        rate: { label: "Rate", kind: "amount", number: true, money: true, toggle: true },
        amount: { label: "Value excl. Tax", kind: "amount", number: true, money: true },
        tax_rate: { label: "Tax %", kind: "percent", number: true, toggle: true },
        sales_tax: { label: "Sales Tax", kind: "amount", number: true, money: true, toggle: true },
        amount_incl_tax: { label: "Value incl. Tax", kind: "amount", number: true, money: true, toggle: true }
    };
    var COLUMN_KEYS = Object.keys(COLUMNS);

    function byId(id) {
        return document.getElementById(id);
    }

    var documentId = byId("review-root").getAttribute("data-document-id");

    // Document list
    var listSection = byId("document-list-section");
    var listMessage = byId("document-list-message");
    var searchInput = byId("document-search");
    var documentCount = byId("document-count");
    var documentTable = byId("document-table");
    var documentTableBody = byId("document-table-body");
    var documentEmpty = byId("document-empty");
    var documentEmptyTitle = byId("document-empty-title");
    var documentEmptyText = byId("document-empty-text");
    var documentEmptyAction = byId("document-empty-action");

    // Workspace, left side
    var reviewSection = byId("document-review-section");
    var workspace = byId("workspace");
    var splitter = byId("splitter");
    var reviewFileIcon = byId("review-file-icon");
    var reviewFilename = byId("review-filename");
    var reviewMeta = byId("review-meta");
    var pageList = byId("page-list");
    var prevPageButton = byId("prev-page");
    var nextPageButton = byId("next-page");
    var pageTitle = byId("page-title");
    var overlayToggle = byId("overlay-toggle");
    var zoomOutButton = byId("zoom-out");
    var zoomFitButton = byId("zoom-fit");
    var zoomInButton = byId("zoom-in");
    var viewerCanvas = byId("viewer-canvas");
    var viewerPage = byId("viewer-page");
    var pageImage = byId("page-image");
    var ocrOverlay = byId("ocr-overlay");
    var pageLoading = byId("page-loading");
    var pageImageMessage = byId("page-image-message");
    var viewerHint = byId("viewer-hint");
    var docBar = byId("doc-bar");
    var docBarCounts = byId("doc-bar-counts");
    var postAllButton = byId("post-all");
    var postAllLabel = byId("post-all-label");

    // Workspace, right side
    var invoiceStatus = byId("invoice-status");
    var tabDetails = byId("tab-details");
    var tabOcr = byId("tab-ocr");
    var panelDetails = byId("panel-details");
    var panelOcr = byId("panel-ocr");
    var reextractButton = byId("reextract-button");
    var formScroll = byId("form-scroll");
    var reviewMessage = byId("review-message");
    var ocrBanner = byId("ocr-banner");
    var ocrBannerText = byId("ocr-banner-text");
    var runOcrButton = byId("run-ocr-button");
    var runOcrLabel = byId("run-ocr-label");
    var invoiceBar = byId("invoice-bar");
    var invoiceBarTitle = byId("invoice-bar-title");
    var invoiceBarPages = byId("invoice-bar-pages");
    var invoiceForm = byId("invoice-form");
    var lineTable = byId("line-table");
    var lineBody = byId("line-body");
    var lineEmpty = byId("line-empty");
    var lineCount = byId("line-items-count");
    var lineSelectAll = byId("line-select-all");
    var addLineButton = byId("add-line");
    var deleteLinesButton = byId("delete-lines");
    var editColumnsButton = byId("edit-columns");
    var columnMenu = byId("column-menu");
    var saveState = byId("save-state");
    var saveDraftButton = byId("save-draft");
    var saveChangesButton = byId("save-changes");
    var postButton = byId("post-invoice");

    // OCR text tab
    var ocrStatusBadge = byId("ocr-status-badge");
    var copyButton = byId("copy-text");
    var ocrDetails = byId("ocr-details");
    var confidenceMeter = byId("confidence-meter");
    var ocrMessage = byId("ocr-message");
    var ocrLines = byId("ocr-lines");

    var fields = {};   // key -> { wrap, input, note, clear, def }
    var state = {
        documents: [],        // the document list
        document: null,       // the open document: { original_filename, ..., ocr: { status, total, done } }
        pages: [],            // [{ page_number, image_url, ocr_status }]
        data: null,           // the invoice of the open page (see invoiceView)
        lines: [],            // the line items being edited
        dirty: false,         // unsaved changes
        currentPage: null,
        pageRequestId: 0,     // newer requests win over older ones
        invoiceRequestId: 0,
        switching: false,     // saving a draft before another invoice opens
        saving: false,
        posting: false,
        postingAll: false,
        polling: false,
        result: null,         // OCR text of the open page
        zoomMode: "fit",
        scale: 1,
        naturalWidth: 0,
        naturalHeight: 0,
        activeInput: null,    // the selected field or line item cell
        activeSource: null,   // { page, line } the selected field was read from
        sources: {},          // field key -> { page, line }
        columns: { hs_code: true, uom: true, quantity: true, rate: true, tax_rate: true, sales_tax: true, amount_incl_tax: true }
    };

    /* =====================================================================
       2. Small helpers
       ===================================================================== */

    /** Keep a number between a minimum and a maximum. */
    function clamp(value, minimum, maximum) {
        return Math.min(maximum, Math.max(minimum, value));
    }

    /** Read a value from the browser storage (it may be switched off). */
    function storageGet(key) {
        try { return window.localStorage.getItem(key); } catch (error) { return null; }
    }

    /** Save a value in the browser storage. */
    function storageSet(key, value) {
        try { window.localStorage.setItem(key, value); } catch (error) { /* Storage is optional. */ }
    }

    /** Scroll an element into view inside a scrollable box (not the whole window). */
    function scrollIntoContainer(container, element) {
        var outer = container.getBoundingClientRect();
        var inner = element.getBoundingClientRect();
        if (inner.top < outer.top) {
            container.scrollTop -= outer.top - inner.top + 12;
        } else if (inner.bottom > outer.bottom) {
            container.scrollTop += inner.bottom - outer.bottom + 12;
        }
    }

    /** An empty line item with every column. */
    function emptyLine() {
        var line = { selected: false };
        COLUMN_KEYS.forEach(function (key) { line[key] = ""; });
        return line;
    }

    /**
     * Read a typed number: "$1,758.5" -> "1758.50". Returns "" for an empty text
     * and null when it is not a number. twoPlaces adds the decimals of money.
     */
    function parseNumber(text, twoPlaces) {
        var s = String(text).replace(/\s/g, "").replace(/[^\d.,\-−]/g, "");
        if (!s) {
            return "";
        }
        var negative = /^[-−]/.test(s);
        s = s.replace(/[-−]/g, "");
        if (!/\d/.test(s)) {
            return null;
        }
        var commas = (s.match(/,/g) || []).length;
        var dots = (s.match(/\./g) || []).length;
        var cleaned = s;
        if (commas && dots) {
            // "1.234,50" or "1,234.50": the last sign is the decimal point.
            var decimal = s.lastIndexOf(",") > s.lastIndexOf(".") ? "," : ".";
            var thousands = decimal === "," ? "." : ",";
            cleaned = s.split(thousands).join("").replace(decimal, ".");
        } else if (commas) {
            // "12,5" is 12.5 but "1,234" is 1234.
            var parts = s.split(",");
            cleaned = parts.length === 2 && parts[1].length !== 3 ? parts[0] + "." + parts[1] : parts.join("");
        } else if (dots > 1) {
            cleaned = s.split(".").join("");
        }
        if (!/^\d+(\.\d+)?$/.test(cleaned)) {
            return null;
        }
        var pieces = cleaned.split(".");
        var whole = pieces[0].replace(/^0+(?=\d)/, "");
        var fraction = pieces[1] || "";
        if (twoPlaces) {
            while (fraction.length < 2) {
                fraction += "0";
            }
        }
        return (negative ? "-" : "") + whole + (fraction ? "." + fraction : "");
    }

    /** "1758.00" -> "1,758.00" */
    function formatMoney(number) {
        if (number === "" || number === null || number === undefined) {
            return "";
        }
        var negative = String(number).charAt(0) === "-";
        var pieces = String(number).replace("-", "").split(".");
        var whole = pieces[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
        return (negative ? "-" : "") + whole + (pieces[1] ? "." + pieces[1] : "");
    }

    /** "Inv No. 3321" -> "3321": the part after a label, when there is one. */
    function afterLabel(text) {
        var match = /[:#]\s*(.+)$/.exec(text) ||
            /(?:no|num|number)\.?\s+([A-Za-z0-9\-\/]*\d[A-Za-z0-9\-\/]*)\s*$/i.exec(text);
        return match ? match[1].trim() : text.trim();
    }

    /**
     * Turn text clicked on the page into a value for a field of this kind.
     * Returns { value, ambiguous } or throws an Error when nothing fits.
     */
    function parseClickedValue(kind, text) {
        var raw = String(text || "").trim();
        if (kind === "date") {
            var iso = /(\d{4})[-\/.](\d{1,2})[-\/.](\d{1,2})/.exec(raw);
            if (iso) {
                return { value: iso[1] + "-" + iso[2].padStart(2, "0") + "-" + iso[3].padStart(2, "0") };
            }
            var dmy = /(\d{1,2})[-\/.](\d{1,2})[-\/.](\d{4})/.exec(raw);
            if (dmy && Number(dmy[2]) <= 12 && Number(dmy[1]) <= 31) {   // day before month (Pakistan style)
                return {
                    value: dmy[3] + "-" + dmy[2].padStart(2, "0") + "-" + dmy[1].padStart(2, "0"),
                    ambiguous: Number(dmy[1]) <= 12 && dmy[1] !== dmy[2]
                };
            }
            throw new Error("No date found in “" + raw + "”.");
        }
        if (kind === "amount" || kind === "quantity" || kind === "percent") {
            var numbers = raw.match(/[-−]?\d[\d,]*(\.\d+)?/g);
            var number = numbers ? parseNumber(numbers[numbers.length - 1], kind === "amount") : null;
            if (number === null || number === "") {
                throw new Error("No number found in “" + raw + "”.");
            }
            return { value: number };
        }
        if (kind === "code") {
            return { value: afterLabel(raw) };
        }
        return { value: raw };
    }

    /* =====================================================================
       3. Talking to the server
       Every request of this page is in this section.
       ===================================================================== */

    var JSON_HEADERS = { Accept: "application/json", "Content-Type": "application/json" };
    var ocrTextCache = {};      // page number -> { seconds, lines } of the open document
    var postingEnabled = null;  // true when the server has a database set up

    function documentUrl(path) {
        return "/api/documents/" + encodeURIComponent(documentId) + (path || "");
    }

    /** The OCR state of the document: { status, total, done }. status: not_started | queued | running | completed | failed */
    async function fetchOcrState() {
        var progress = await App.apiRequest(documentUrl("/ocr"));
        var names = { done: "completed", failed: "failed", queued: "queued", running: "running" };
        var total = progress.page_count || 0;
        return {
            status: progress.ocr_status ? (names[progress.ocr_status] || progress.ocr_status) : "not_started",
            total: total,
            done: Math.min(progress.pages_done || 0, total)
        };
    }

    /** The OCR state of one page: completed, failed or pending. */
    function pageOcrStatus(ocr, pageNumber) {
        if (pageNumber <= ocr.done) {
            return "completed";
        }
        return ocr.status === "failed" ? "failed" : "pending";
    }

    /** The OCR text lines of one page (lines with text only), loaded once. null when there is none yet. */
    async function fetchPageText(pageNumber) {
        if (!ocrTextCache[pageNumber]) {
            try {
                var result = await App.apiRequest(documentUrl("/ocr/pages/" + pageNumber));
                ocrTextCache[pageNumber] = {
                    seconds: result.seconds,
                    lines: (result.lines || []).filter(function (line) { return line.text && line.text.trim(); })
                };
            } catch (error) {
                return null;
            }
        }
        return ocrTextCache[pageNumber];
    }

    /** "Post to database" is shown only when the server can reach a database (asked once). */
    async function isPostingEnabled() {
        if (postingEnabled === null) {
            try {
                var health = await App.apiRequest("/api/health");
                postingEnabled = Boolean(health.oracle && health.oracle.configured);
            } catch (error) {
                postingEnabled = false;
            }
        }
        return postingEnabled;
    }

    /** The OCR line a value was read from (its index), or null. Used to mark it on the page. */
    function findSourceLine(lines, value) {
        function loose(text) {
            return String(text || "").toLowerCase().replace(/[^a-z0-9]/g, "");
        }
        var wanted = loose(value);
        if (wanted.length < 2) {
            return null;
        }
        for (var index = 0; index < lines.length; index++) {
            var text = loose(lines[index].text);
            if (text && (text.indexOf(wanted) !== -1 || (text.length > 3 && wanted.indexOf(text) !== -1))) {
                return index;
            }
        }
        return null;
    }

    /**
     * Load the invoice of one page and return what the form shows:
     *   { page, status, values, sources, line_items, ocrReady,
     *     posting: { enabled, posted_at, staging_id, last_error },
     *     summary: { invoices, saved, draft, posted },
     *     invoice: { index, count, pages: [first page of every invoice], statuses: [...] } }
     */
    async function invoiceView(pageNumber) {
        var all;
        try {
            all = await App.apiRequest(documentUrl("/invoice-data"));
        } catch (error) {
            if (error.code !== "OCR_NOT_DONE") {
                throw error;
            }
            return emptyInvoiceView(pageNumber);   // OCR still running: empty form, the banner shows the progress
        }
        var invoices = all.invoices;
        var index = 0;
        invoices.forEach(function (item, position) {
            if (item.page === pageNumber) {
                index = position;
            }
        });
        var invoice = invoices[index];
        var ocr = await fetchPageText(invoice.page);
        var lines = ocr ? ocr.lines : [];

        // Remember which OCR line each value was read from.
        var sources = {};
        Object.keys(invoice.extracted).forEach(function (key) {
            var line = invoice.extracted[key] ? findSourceLine(lines, invoice.extracted[key]) : null;
            if (line !== null) {
                sources[key] = { page: invoice.page, line: line };
            }
        });
        var values = {};
        Object.keys(invoice.values).forEach(function (key) {
            values[key] = invoice.values[key] || "";
        });
        var summary = { invoices: invoices.length, saved: 0, draft: 0, posted: 0 };
        invoices.forEach(function (item) {
            if (summary[item.status] !== undefined) {
                summary[item.status] += 1;
            }
        });
        var posting = invoice.posting || {};
        return {
            page: invoice.page,
            status: invoice.status,
            values: values,
            sources: sources,
            line_items: invoice.line_items || [],
            ocrReady: true,
            posting: {
                enabled: await isPostingEnabled(),
                posted_at: posting.posted_at || null,
                staging_id: posting.staging_id || null,
                last_error: posting.last_error || null
            },
            summary: summary,
            invoice: {
                index: index + 1,
                count: invoices.length,
                pages: invoices.map(function (item) { return item.page; }),
                statuses: invoices.map(function (item) { return item.status; })
            }
        };
    }

    /** The form before OCR has finished: no values yet. */
    function emptyInvoiceView(pageNumber) {
        var values = {};
        FIELD_KEYS.forEach(function (key) { values[key] = ""; });
        return {
            page: pageNumber,
            status: "needs_review",
            values: values,
            sources: {},
            line_items: [],
            ocrReady: false,
            posting: { enabled: false },
            summary: null,
            invoice: { index: pageNumber, count: state.pages.length, pages: [], statuses: [] }
        };
    }

    /** Save one invoice (status "draft" or "saved"). Empty values are sent as null. */
    async function saveInvoice(pageNumber, status, values, lineItems) {
        var sent = {};
        Object.keys(values).forEach(function (key) {
            sent[key] = values[key] === "" ? null : values[key];
        });
        try {
            await App.apiRequest(documentUrl("/invoice-data/pages/" + pageNumber), {
                method: "PUT",
                headers: JSON_HEADERS,
                body: JSON.stringify({ values: sent, status: status, line_items: lineItems })
            });
        } catch (error) {
            // The server lists the empty required fields: show each under its field.
            var missing = error.details && error.details.missing;
            if (Array.isArray(missing)) {
                error.details = missing.map(function (key) {
                    return { field: key, message: (FIELDS[key] ? FIELDS[key].label : key) + " is required." };
                });
            }
            throw error;
        }
        return invoiceView(pageNumber);
    }

    /** Post the saved invoice of one page to the database. */
    async function postToDatabase(pageNumber) {
        await App.apiRequest(documentUrl("/invoice-data/post"), {
            method: "POST",
            headers: JSON_HEADERS,
            body: JSON.stringify({ page: pageNumber })
        });
    }

    /* =====================================================================
       4. Document list (no document open)
       ===================================================================== */

    /** Show grey placeholder rows while the list loads. */
    function renderListSkeleton() {
        documentTableBody.textContent = "";
        for (var row = 0; row < 4; row += 1) {
            var tr = App.el("tr", "skeleton-row");
            ["70%", "55%", "30%", "50%", "50%", "20%"].forEach(function (width) {
                var cell = App.el("td");
                var bar = App.el("span", "skeleton skeleton--line");
                bar.style.width = width;
                cell.appendChild(bar);
                tr.appendChild(cell);
            });
            documentTableBody.appendChild(tr);
        }
    }

    /** Load all documents and show the list. */
    async function loadDocumentList() {
        listSection.hidden = false;
        renderListSkeleton();
        try {
            state.documents = await App.apiRequest("/api/documents");
        } catch (error) {
            documentTableBody.textContent = "";
            documentTable.hidden = true;
            App.showMessage(listMessage, "error", error.message);
            return;
        } finally {
            documentTable.setAttribute("aria-busy", "false");
        }
        renderDocumentList();
    }

    /** True when the document matches the search text. */
    function matchesSearch(item, query) {
        if (!query) {
            return true;
        }
        return String(item.original_filename || "").toLowerCase().indexOf(query) !== -1 ||
            String(item.reference_no || "").toLowerCase().indexOf(query) !== -1 ||
            item.document_id.indexOf(query) !== -1;
    }

    /** Draw the document list, filtered by the search text. */
    function renderDocumentList() {
        var query = searchInput.value.trim().toLowerCase();
        var visible = state.documents.filter(function (item) { return matchesSearch(item, query); });
        var total = state.documents.length;

        documentTableBody.textContent = "";
        visible.forEach(function (item, index) {
            documentTableBody.appendChild(createDocumentRow(item, index));
        });

        documentCount.textContent = query
            ? visible.length + " of " + total + " documents"
            : total + (total === 1 ? " document" : " documents");
        documentTable.hidden = visible.length === 0;
        documentEmpty.hidden = visible.length !== 0;
        if (visible.length === 0 && total === 0) {
            documentEmptyTitle.textContent = "No documents yet";
            documentEmptyText.textContent = "Upload a PDF or image to see it here.";
            documentEmptyAction.hidden = false;
        } else if (visible.length === 0) {
            documentEmptyTitle.textContent = "No matching documents";
            documentEmptyText.textContent = "Nothing matches “" + searchInput.value.trim() + "”.";
            documentEmptyAction.hidden = true;
        }
    }

    /** Create one row of the document list. */
    function createDocumentRow(item, index) {
        var href = App.url("/review/" + encodeURIComponent(item.document_id));
        var row = App.el("tr", "doc-row");
        row.setAttribute("data-href", href);
        row.style.animationDelay = Math.min(index * 30, 300) + "ms";

        // File: badge, name and reference number
        var fileCell = App.el("td");
        var fileWrap = App.el("div", "doc-row__file");
        var badge = App.el("span", "file-badge is-pdf");
        badge.appendChild(App.icon("file"));
        fileWrap.appendChild(badge);
        var textWrap = App.el("div");
        textWrap.style.minWidth = "0";
        var link = App.el("a", "doc-row__name", item.original_filename);
        link.href = href;
        link.title = item.original_filename;
        textWrap.appendChild(link);
        var reference = App.el("span", "doc-row__id", item.reference_no || item.document_id.slice(0, 12) + "…");
        reference.title = "Document ID: " + item.document_id;
        textWrap.appendChild(reference);
        fileWrap.appendChild(textWrap);
        fileCell.appendChild(fileWrap);

        var dateCell = App.el("td", "doc-row__date", App.formatRelativeTime(item.created_at));
        dateCell.title = App.formatDateTime(item.created_at);
        var pagesCell = App.el("td", "doc-table__num", item.page_count);

        var ocrNames = { done: "completed", failed: "failed", queued: "queued", running: "running" };
        var ocrCell = App.el("td");
        ocrCell.appendChild(App.createStatusBadge(item.ocr_status ? (ocrNames[item.ocr_status] || item.ocr_status) : "not_started"));

        // Review: status, and "2 / 5 saved" when the document has more than one invoice
        var reviewCell = App.el("td");
        var review = item.review;
        if (review && review.status) {
            reviewCell.appendChild(App.createStatusBadge(review.status));
            if (review.invoice_count > 1) {
                var countText = App.el("span", "text-muted", " " + review.saved_count + " / " + review.invoice_count + " saved");
                countText.title = review.invoice_count + " invoices: " + review.saved_count + " saved, " + (review.draft_count || 0) + " draft";
                reviewCell.appendChild(countText);
            }
        } else {
            reviewCell.appendChild(App.el("span", "text-muted", DASH));
        }

        // Delete button and arrow
        var actionsCell = App.el("td");
        var actions = App.el("div", "doc-row__actions");
        actionsCell.appendChild(actions);
        var deleteButton = App.el("button", "doc-row__delete");
        deleteButton.type = "button";
        deleteButton.setAttribute("data-delete-id", item.document_id);
        deleteButton.setAttribute("aria-label", "Delete " + item.original_filename);
        deleteButton.title = "Delete document";
        deleteButton.appendChild(App.icon("trash"));
        actions.appendChild(deleteButton);
        actions.appendChild(App.icon("chevron-right", "doc-row__chevron"));

        [fileCell, dateCell, pagesCell, ocrCell, reviewCell, actionsCell].forEach(function (cell) {
            row.appendChild(cell);
        });
        return row;
    }

    /** Ask, then delete a whole document (file, page pictures, OCR text and invoice data). */
    async function deleteDocument(id, button) {
        var item = state.documents.filter(function (doc) { return doc.document_id === id; })[0];
        if (!item) {
            return;
        }
        var name = item.original_filename + (item.reference_no ? " (" + item.reference_no + ")" : "");
        if (!window.confirm("Delete " + name + "?\n\nThe uploaded file, page images, OCR text and all saved or draft data " +
                "will be removed. This cannot be undone.")) {
            return;
        }
        button.disabled = true;
        App.clearMessage(listMessage);
        try {
            await App.apiRequest("/api/documents/" + encodeURIComponent(id), { method: "DELETE", headers: { Accept: "application/json" } });
        } catch (error) {
            button.disabled = false;
            App.showMessage(listMessage, "error", error.message);
            App.toast({ type: "error", title: "Not deleted", message: error.message });
            return;
        }
        state.documents = state.documents.filter(function (doc) { return doc.document_id !== id; });
        renderDocumentList();
        App.toast({ type: "success", title: "Document deleted", message: name, timeout: 3000 });
    }

    /* =====================================================================
       5. Workspace and invoice form
       ===================================================================== */

    /** Open the document: its pages, its OCR state and the invoice of the first page. */
    async function loadDocument() {
        reviewSection.hidden = false;
        restoreLayout();
        try {
            var info = await App.apiRequest(documentUrl());
            var ocr = await fetchOcrState();
            applyDocument(info, ocr);
        } catch (error) {
            reviewFilename.textContent = "Document not available";
            App.showMessage(reviewMessage, "error", error.message);
            disableForm();
            return;
        }
        if (state.pages.length) {
            selectPage(Math.min(pageFromHash() || 1, state.pages.length));
        } else {
            App.showMessage(reviewMessage, "warning", "This document has no page images.");
        }
        await loadInvoiceData(state.currentPage);
        if (isOcrRunning()) {
            startPolling();
        }
    }

    /** Lock the form (the document could not be loaded). */
    function disableForm() {
        saveDraftButton.disabled = true;
        saveChangesButton.disabled = true;
        addLineButton.disabled = true;
        invoiceForm.querySelectorAll("input, select").forEach(function (input) { input.disabled = true; });
    }

    /** Show the document: file name and details at the top, and the page thumbnails. */
    function applyDocument(info, ocr) {
        var count = info.page_count || 0;
        var pdf = info.file_type === "pdf";
        state.document = { original_filename: info.original_filename, ocr: ocr };
        state.pages = [];
        for (var number = 1; number <= count; number++) {
            state.pages.push({ page_number: number, image_url: documentUrl("/pages/" + number), ocr_status: pageOcrStatus(ocr, number) });
        }
        reviewFilename.textContent = info.original_filename;
        reviewFilename.title = info.original_filename;
        document.title = info.original_filename + " | Invoice Review";
        reviewFileIcon.className = "file-badge" + (pdf ? " is-pdf" : "");
        reviewFileIcon.textContent = "";
        reviewFileIcon.appendChild(App.icon(pdf ? "file" : "image"));
        reviewMeta.textContent = (info.reference_no ? info.reference_no + " · " : "") +
            String(info.file_type || "").toUpperCase() + " · " + count + (count === 1 ? " page" : " pages") + " · " +
            (info.dpi ? info.dpi + " DPI" : "original resolution");
        renderThumbnails();
        updateOcrBanner();
    }

    /** True when the open page's invoice is the one in the form. (One page = one invoice.) */
    function invoiceContains(pageNumber) {
        return Boolean(state.data && state.data.page === pageNumber);
    }

    /** Show or hide the "reading invoice" animation. */
    function setInvoiceLoading(loading) {
        invoiceForm.classList.toggle("is-loading", loading);
        invoiceBar.classList.toggle("is-loading", loading);
        invoiceForm.setAttribute("aria-busy", loading ? "true" : "false");
        syncFormWithPage();
    }

    /** While the form holds the invoice of another page (still loading, or loading failed) it is locked. */
    function syncFormWithPage() {
        var mismatch = Boolean(state.currentPage && state.data && !invoiceContains(state.currentPage));
        invoiceForm.classList.toggle("is-stale", mismatch && !invoiceForm.classList.contains("is-loading"));
        updateInvoiceBar();
    }

    /** After saving or re-reading: if the open page has another invoice, load it. */
    function ensureInvoiceMatchesPage() {
        if (state.currentPage && state.data && !invoiceContains(state.currentPage)) {
            loadInvoiceData(state.currentPage);
        }
    }

    /** Load the invoice of a page into the form. Older answers are ignored. */
    async function loadInvoiceData(pageNumber) {
        var requestId = ++state.invoiceRequestId;
        setInvoiceLoading(true);
        try {
            var data = await invoiceView(pageNumber || 1);
            if (requestId === state.invoiceRequestId) {
                applyInvoiceData(data);
            }
        } catch (error) {
            if (requestId === state.invoiceRequestId) {
                App.showMessage(reviewMessage, "error", error.message);
            }
        } finally {
            if (requestId === state.invoiceRequestId) {
                setInvoiceLoading(false);
            }
        }
    }

    /** Open another page. Unsaved changes are first saved as a draft (every page is its own invoice). */
    async function goToPage(pageNumber) {
        if (!state.pages[pageNumber - 1] || state.switching) {
            return;
        }
        var otherInvoice = !invoiceContains(pageNumber);
        if (otherInvoice && state.dirty) {
            state.switching = true;
            var saved = await save("draft", true);
            state.switching = false;
            if (!saved) {
                return;   // Stay, so the user can fix the values.
            }
        }
        selectPage(pageNumber);
        if (otherInvoice) {
            await loadInvoiceData(pageNumber);
        }
    }

    /** The bar that says "Invoice 2 of 5 · Page 2". Hidden for a one-page document. */
    function updateInvoiceBar() {
        if (!state.data || !state.currentPage) {
            invoiceBar.hidden = true;
            return;
        }
        if (invoiceContains(state.currentPage)) {
            invoiceBarTitle.textContent = "Invoice " + state.data.invoice.index + " of " + state.data.invoice.count;
        } else {
            invoiceBarTitle.textContent = invoiceForm.classList.contains("is-loading") ? "Reading invoice…" : "Invoice not loaded";
        }
        invoiceBarPages.textContent = "Page " + state.currentPage;
        invoiceBar.hidden = state.pages.length <= 1;
    }

    /** Connect each form field to its elements. */
    function bindFields() {
        FIELD_KEYS.forEach(function (key) {
            var wrap = invoiceForm.querySelector('[data-key="' + key + '"]');
            fields[key] = {
                wrap: wrap,
                input: wrap.querySelector("input, select"),
                note: wrap.querySelector("[data-note]"),
                clear: wrap.querySelector(".input-wrap__clear"),
                def: FIELDS[key]
            };
        });
    }

    /** Select the currency and show it in front of every money field ("PKR Rs"). */
    function setCurrency(code) {
        var select = fields.currency.input;
        code = code || "";
        if (code && !select.querySelector('option[value="' + code + '"]')) {
            var option = App.el("option", null, code);
            option.value = code;
            select.appendChild(option);
        }
        select.value = code;
        var symbol = CURRENCY_SYMBOLS[code] || "";
        var prefix = code ? (symbol && symbol !== code ? code + " " + symbol : code) : "";
        invoiceForm.querySelectorAll("[data-currency-prefix]").forEach(function (element) {
            element.textContent = prefix;
        });
        invoiceForm.querySelectorAll(".input-wrap--money .form-input").forEach(function (input) {
            input.style.paddingLeft = Math.max(44, 20 + prefix.length * 8) + "px";
        });
    }

    /** Put a value into one field (money as 1,234.50). */
    function setFieldValue(key, value) {
        var field = fields[key];
        value = value === null || value === undefined ? "" : String(value);
        if (key === "currency") {
            setCurrency(value);
        } else if (field.def.kind === "amount") {
            field.input.value = formatMoney(value);
        } else {
            field.input.value = value;
        }
        updateClearButton(key);
    }

    /** The value of a field as it is saved. Returns { value, error }. */
    function readField(key) {
        var field = fields[key];
        var text = field.input.value.trim();
        if (field.def.kind === "amount") {
            var number = parseNumber(text, true);
            if (number === null) {
                return { value: text, error: field.def.label + " must be a number such as 1,234.50." };
            }
            return { value: number, error: null };
        }
        if (field.def.kind === "quantity" || field.def.kind === "percent") {
            var plain = parseNumber(text.replace("%", ""), false);
            if (plain === null) {
                return { value: text, error: field.def.label + " must be a number." };
            }
            return { value: plain, error: null };
        }
        return { value: text, error: null };
    }

    /** Show the small x button of a field only when it has a value. */
    function updateClearButton(key) {
        var field = fields[key];
        if (field.clear) {
            field.clear.hidden = !field.input.value || field.input.disabled;
        }
    }

    /** Empty the note under a field (only error messages are shown there). */
    function resetNote(key) {
        var field = fields[key];
        if (!field.wrap.classList.contains("has-error")) {
            field.note.className = "field__note";
            field.note.textContent = "";
        }
    }

    /** Remove the error of one field. */
    function clearFieldError(key) {
        fields[key].wrap.classList.remove("has-error");
        fields[key].input.removeAttribute("aria-invalid");
    }

    /** Show an error under one field. */
    function setFieldError(key, message) {
        var field = fields[key];
        field.wrap.classList.add("has-error");
        field.input.setAttribute("aria-invalid", "true");
        field.note.className = "field__note is-error";
        field.note.textContent = message;
    }

    /** Remember whether there are unsaved changes. */
    function setDirty(dirty) {
        state.dirty = dirty;
        saveState.classList.toggle("is-dirty", dirty);
        saveState.textContent = dirty ? "Unsaved changes" : "";
        updatePostButton();
    }

    /** Fill the form and the line items with the invoice from the server. */
    function applyInvoiceData(data) {
        clearActiveInput();
        state.data = data;
        state.sources = {};
        Object.keys(data.sources).forEach(function (key) {
            state.sources[key] = data.sources[key];
        });
        FIELD_KEYS.forEach(function (key) {
            clearFieldError(key);
        });
        setCurrency(data.values.currency);
        FIELD_KEYS.forEach(function (key) {
            if (key !== "currency") {
                setFieldValue(key, data.values[key]);
            }
        });
        state.lines = data.line_items.map(function (item) {
            var line = emptyLine();
            COLUMN_KEYS.forEach(function (key) {
                line[key] = item[key] || "";
            });
            return line;
        });
        renderLines();
        FIELD_KEYS.forEach(resetNote);
        invoiceStatus.textContent = "";
        invoiceStatus.appendChild(App.createStatusBadge(data.status));
        reextractButton.hidden = !data.ocrReady;
        setDirty(false);
        updateOcrBanner();
        applyPostingState();
        updateDocBar();
        syncFormWithPage();
        updateThumbnailStates();
    }

    /** True when the open invoice is posted to the database (then it is read-only). */
    function isPosted() {
        return Boolean(state.data && state.data.status === "posted");
    }

    /** "Post to database": shown until the invoice is posted, usable only for a saved invoice without changes. */
    function updatePostButton() {
        var enabled = Boolean(state.data && state.data.posting && state.data.posting.enabled);
        var saved = Boolean(state.data && state.data.status === "saved");
        postButton.hidden = isPosted();
        postButton.disabled = !enabled || !saved || state.dirty || state.posting;
        if (!enabled) {
            postButton.title = "Posting to the database is not set up in this project.";
        } else if (state.dirty) {
            postButton.title = "Save your changes first.";
        } else if (state.data && !saved) {
            postButton.title = "Use Save changes first. Only saved invoices can be posted.";
        } else {
            postButton.title = "Send this saved invoice to the database. It cannot be changed afterwards.";
        }
    }

    /** Lock the form of a posted invoice and show where it went. */
    function applyPostingState() {
        var posted = isPosted();
        var posting = (state.data && state.data.posting) || {};
        panelDetails.classList.toggle("is-posted", posted);
        panelDetails.querySelectorAll("input, select, textarea").forEach(function (input) {
            if (input.closest(".column-menu")) {
                return;
            }
            input.readOnly = posted;
            if (input.type === "checkbox" || input.tagName === "SELECT") {
                input.disabled = posted;
            }
        });
        addLineButton.disabled = true;   // new line items are not added in this project
        addLineButton.title = "This project does not store line items yet.";
        saveDraftButton.hidden = posted;
        saveChangesButton.hidden = posted;
        reextractButton.hidden = posted || !(state.data && state.data.ocrReady);
        if (posted) {
            clearActiveInput();
            saveState.textContent = "Posted to database" +
                (posting.staging_id ? " · ID " + posting.staging_id : "") +
                (posting.posted_at ? " · " + App.formatRelativeTime(posting.posted_at) : "");
        } else if (posting.last_error && state.data.status === "saved" && !state.dirty) {
            saveState.textContent = "Last post failed: " + posting.last_error;
        }
        updatePostButton();
    }

    /** First pages of the invoices that are saved but not posted yet. */
    function savedInvoicePages() {
        var invoice = (state.data && state.data.invoice) || { pages: [], statuses: [] };
        return invoice.pages.filter(function (page, index) { return invoice.statuses[index] === "saved"; });
    }

    /** The line under the file name: "5 invoices · 2 saved · 1 posted" and "Post all saved". */
    function updateDocBar() {
        var summary = state.data && state.data.summary;
        if (!summary || !summary.invoices) {
            docBar.hidden = true;
            return;
        }
        var parts = [summary.invoices + (summary.invoices === 1 ? " invoice" : " invoices"), summary.saved + " saved"];
        if (summary.draft) {
            parts.push(summary.draft + " draft");
        }
        parts.push(summary.posted + " posted");
        docBarCounts.textContent = parts.join(" · ");
        docBar.hidden = false;
        if (state.postingAll) {
            return;   // The button shows the progress.
        }
        var waiting = savedInvoicePages().length;
        postAllButton.hidden = !state.data.posting.enabled || waiting === 0;
        postAllButton.disabled = state.posting;
        postAllLabel.textContent = "Post all saved (" + waiting + ")";
    }

    /* =====================================================================
       6. Line items
       ===================================================================== */

    /** Create one editable cell of the line items table. */
    function createCellInput(rowIndex, key, value) {
        var column = COLUMNS[key];
        var input = App.el("input", "cell-input" + (column.number ? " cell-input--num" : ""));
        input.type = "text";
        input.value = column.money ? formatMoney(value) : value;
        input.setAttribute("data-row", String(rowIndex));
        input.setAttribute("data-col", key);
        input.setAttribute("aria-label", column.label + ", line " + (rowIndex + 1));
        input.autocomplete = "off";
        input.spellcheck = false;
        if (column.number) {
            input.inputMode = "decimal";
        }
        return input;
    }

    /** Draw the line items table. */
    function renderLines() {
        lineBody.textContent = "";
        state.lines.forEach(function (line, index) {
            var row = App.el("tr");
            if (line.selected) {
                row.classList.add("is-selected");
            }
            var checkCell = App.el("td", "line-table__check");
            var check = App.el("input");
            check.type = "checkbox";
            check.checked = line.selected;
            check.setAttribute("data-select", String(index));
            check.setAttribute("aria-label", "Select line " + (index + 1));
            checkCell.appendChild(check);
            row.appendChild(checkCell);
            row.appendChild(App.el("td", "line-table__serial", index + 1));
            COLUMN_KEYS.forEach(function (key) {
                var cell = App.el("td");
                cell.setAttribute("data-col", key);
                cell.appendChild(createCellInput(index, key, line[key]));
                row.appendChild(cell);
            });
            lineBody.appendChild(row);
        });
        var count = state.lines.length;
        lineEmpty.hidden = count !== 0;
        lineCount.textContent = count ? count + (count === 1 ? " item" : " items") : "";
        updateLineSelection();
    }

    /** The delete button works only when rows are selected. */
    function updateLineSelection() {
        var selected = state.lines.filter(function (line) { return line.selected; }).length;
        deleteLinesButton.disabled = selected === 0;
        lineSelectAll.checked = state.lines.length > 0 && selected === state.lines.length;
        lineSelectAll.indeterminate = selected > 0 && selected < state.lines.length;
    }

    /** Add an empty row. */
    function addLine() {
        state.lines.push(emptyLine());
        renderLines();
        setDirty(true);
        var inputs = lineBody.querySelectorAll('[data-col="description"] input');
        inputs[inputs.length - 1].focus();
    }

    /** Delete the selected rows. */
    function deleteSelectedLines() {
        state.lines = state.lines.filter(function (line) { return !line.selected; });
        renderLines();
        setDirty(true);
    }

    /** Show or hide the table columns chosen in "Edit Columns". */
    function applyColumnVisibility() {
        Object.keys(state.columns).forEach(function (key) {
            lineTable.classList.toggle("hide-" + key, !state.columns[key]);
        });
        columnMenu.querySelectorAll("[data-column-toggle]").forEach(function (box) {
            box.checked = state.columns[box.getAttribute("data-column-toggle")];
        });
    }

    /** Open or close the "Edit Columns" menu. */
    function toggleColumnMenu(show) {
        columnMenu.hidden = !show;
        editColumnsButton.setAttribute("aria-expanded", String(show));
    }

    /* =====================================================================
       7. Click the page to fill a field
       ===================================================================== */

    /** What the input is: { kind, label, key } for a form field, { kind, label, column, row } for a table cell. */
    function describeInput(input) {
        if (!input) {
            return null;
        }
        var wrap = input.closest("[data-key]");
        if (wrap && invoiceForm.contains(input)) {
            var key = wrap.getAttribute("data-key");
            return { kind: FIELDS[key].kind, label: FIELDS[key].label, key: key };
        }
        if (input.hasAttribute("data-col")) {
            var column = input.getAttribute("data-col");
            var row = Number(input.getAttribute("data-row"));
            return { kind: COLUMNS[column].kind, label: COLUMNS[column].label + " (line " + (row + 1) + ")", column: column, row: row };
        }
        return null;
    }

    /** True when clicked text may be copied into this input. */
    function isFillable(description) {
        return !isPosted() && Boolean(description) && description.kind !== "select";
    }

    /** Select a field: the next text clicked on the page fills it. */
    function setActiveInput(input) {
        if (state.activeInput === input) {
            return;
        }
        clearActiveInput();
        var description = describeInput(input);
        if (!description) {
            return;
        }
        state.activeInput = input;
        if (description.key) {
            fields[description.key].wrap.classList.add("is-active");
        } else {
            input.classList.add("is-active");
        }
        workspace.classList.toggle("pick-mode", isFillable(description));
        updateHint();
        showSource(description.key ? state.sources[description.key] || null : null);
    }

    /** Unselect the selected field. */
    function clearActiveInput() {
        if (state.activeInput) {
            var description = describeInput(state.activeInput);
            if (description && description.key) {
                fields[description.key].wrap.classList.remove("is-active");
            } else {
                state.activeInput.classList.remove("is-active");
            }
        }
        state.activeInput = null;
        workspace.classList.remove("pick-mode");
        showSource(null);
        updateHint();
    }

    /** The hint under the page: what clicking on the page will do. */
    function updateHint() {
        var description = describeInput(state.activeInput);
        viewerHint.textContent = "";
        viewerHint.appendChild(App.icon("pointer"));
        if (isFillable(description)) {
            viewerHint.appendChild(document.createTextNode("Selected: "));
            viewerHint.appendChild(App.el("strong", null, description.label));
            viewerHint.appendChild(document.createTextNode(". Click the matching text on the invoice to fill it in (Esc to cancel)."));
        } else {
            viewerHint.appendChild(document.createTextNode("Select a field on the right, then click the matching text on the invoice to fill it in."));
        }
    }

    /** Mark the OCR line the selected field was read from. source: { page, line } or null. */
    function showSource(source) {
        state.activeSource = source;
        if (source && source.page !== state.currentPage && source.page <= state.pages.length) {
            selectPage(source.page);
            ensureInvoiceMatchesPage();
            return;
        }
        applySourceMark();
    }

    /** Draw the "read from here" mark on the page. */
    function applySourceMark() {
        ocrOverlay.querySelectorAll(".is-source").forEach(function (shape) { shape.classList.remove("is-source"); });
        var source = state.activeSource;
        if (!source || source.page !== state.currentPage) {
            return;
        }
        var box = ocrOverlay.querySelector('[data-line="' + source.line + '"]');
        if (box) {
            box.classList.add("is-source");
            centerBoxInViewer(box);
        }
    }

    /** Copy the clicked OCR line into the selected field or cell. */
    function fillFromLine(line, lineIndex) {
        var input = state.activeInput;
        var description = describeInput(input);
        if (!isFillable(description)) {
            return;
        }
        var parsed;
        try {
            parsed = parseClickedValue(description.kind, line.text);
        } catch (error) {
            App.toast({ type: "warning", title: "Could not fill " + description.label, message: error.message, timeout: 4500 });
            return;
        }
        if (description.key) {
            setFieldValue(description.key, parsed.value);
            state.sources[description.key] = { page: state.currentPage, line: lineIndex };
            state.activeSource = state.sources[description.key];
            applySourceMark();
            clearFieldError(description.key);
            resetNote(description.key);
        } else {
            state.lines[description.row][description.column] = parsed.value;
            input.value = COLUMNS[description.column].money ? formatMoney(parsed.value) : parsed.value;
            input.classList.remove("is-invalid");
        }
        setDirty(true);
        if (parsed.ambiguous) {
            App.toast({ type: "info", title: "Check the date", message: "The day and month could be read either way.", timeout: 4000 });
        }
    }

    /* =====================================================================
       8. Save, re-read, post
       ===================================================================== */

    /** Read the form and the line items. Returns { values, lineItems, errors }. */
    function collectForm(status) {
        var errors = [];
        var values = {};
        FIELD_KEYS.forEach(function (key) {
            var result = readField(key);
            values[key] = result.value;
            if (result.error) {
                errors.push({ field: key, message: result.error });
            } else if (status === "saved" && FIELDS[key].required && !result.value) {
                errors.push({ field: key, message: FIELDS[key].label + " is required." });
            }
        });

        var lineItems = [];
        state.lines.forEach(function (line, index) {
            var item = {};
            COLUMN_KEYS.forEach(function (key) {
                var column = COLUMNS[key];
                var text = String(line[key] || "").trim();
                if (!column.number) {
                    item[key] = text;
                    return;
                }
                var number = parseNumber(text.replace("%", ""), Boolean(column.money));
                if (number === null) {
                    errors.push({ field: "line_items." + index + "." + key, message: column.label + " of line " + (index + 1) + " must be a number." });
                }
                item[key] = number === null ? text : number;
            });
            lineItems.push(item);
        });
        return { values: values, lineItems: lineItems, errors: errors };
    }

    /** Show errors under their fields or cells, and move to the first one. */
    function showErrors(errors) {
        var first = null;
        errors.forEach(function (error) {
            var match = /^line_items\.(\d+)\.(\w+)$/.exec(error.field);
            if (match) {
                var cell = lineBody.querySelector('[data-row="' + match[1] + '"][data-col="' + match[2] + '"]');
                if (cell) {
                    cell.classList.add("is-invalid");
                    first = first || cell;
                }
            } else if (fields[error.field]) {
                setFieldError(error.field, error.message);
                first = first || fields[error.field].input;
            }
        });
        if (first) {
            tabDetails.click();
            first.scrollIntoView({ block: "center", behavior: "smooth" });
            first.focus({ preventScroll: true });
        }
    }

    /** Remove all errors. */
    function clearErrors() {
        FIELD_KEYS.forEach(clearFieldError);
        lineBody.querySelectorAll(".is-invalid").forEach(function (cell) { cell.classList.remove("is-invalid"); });
        App.clearMessage(reviewMessage);
    }

    /**
     * Save the invoice in the form as "draft" or "saved". automatic = saved as a draft
     * because another page is opened. Returns true when saved.
     */
    async function save(status, automatic) {
        if (state.saving) {
            return false;
        }
        if (invoiceForm.classList.contains("is-loading") ||
            (!automatic && state.currentPage && state.data && !invoiceContains(state.currentPage))) {
            App.toast({ type: "info", title: "Please wait", message: "The invoice of this page is still loading." });
            return false;
        }
        clearErrors();
        var form = collectForm(status);
        if (form.errors.length) {
            showErrors(form.errors);
            FIELD_KEYS.forEach(resetNote);
            var title = automatic ? "Draft not saved: some values are not valid"
                : status === "saved" ? "Fill in the required fields" : "Some values are not valid";
            App.toast({ type: "error", title: title, message: form.errors[0].message });
            return false;
        }

        state.saving = true;
        saveDraftButton.disabled = true;
        saveChangesButton.disabled = true;
        try {
            var data = await saveInvoice(state.data.page, status, form.values, form.lineItems);
            state.invoiceRequestId++;
            applyInvoiceData(data);
            if (!automatic) {
                ensureInvoiceMatchesPage();
            }
            App.toast({
                type: "success",
                title: automatic ? "Draft saved automatically" : status === "draft" ? "Draft saved" : "Changes saved",
                message: data.invoice.count > 1 ? "Invoice " + data.invoice.index + " of " + data.invoice.count : "",
                timeout: automatic ? 2000 : 3000
            });
            return true;
        } catch (error) {
            if (Array.isArray(error.details) && error.details.length) {
                showErrors(error.details);
            }
            App.showMessage(reviewMessage, "error", error.message);
            App.toast({ type: "error", title: "Not saved", message: error.message });
            return false;
        } finally {
            state.saving = false;
            saveDraftButton.disabled = false;
            saveChangesButton.disabled = false;
        }
    }

    /** Read every invoice of the document again from the OCR text (posted invoices stay as they are). */
    async function reextract() {
        var summary = (state.data && state.data.summary) || {};
        if ((state.dirty || summary.saved || summary.draft) &&
            !window.confirm("Read every invoice of this document again from the OCR text? " +
                "All saved values and corrections in this document will be replaced.")) {
            return;
        }
        reextractButton.disabled = true;
        try {
            await App.apiRequest(documentUrl("/invoice-data/extract"), { method: "POST" });
            var data = await invoiceView(state.currentPage);
            state.invoiceRequestId++;
            applyInvoiceData(data);
            ensureInvoiceMatchesPage();
            App.toast({ type: "success", title: "Invoice read again", timeout: 2500 });
        } catch (error) {
            App.showMessage(reviewMessage, "error", error.message);
        } finally {
            reextractButton.disabled = false;
        }
    }

    /** Post the open (saved) invoice to the database. */
    async function postInvoice() {
        if (!state.data || state.data.status !== "saved" || state.dirty || state.posting) {
            return;
        }
        var invoice = state.data.invoice;
        var label = invoice.count > 1 ? "invoice " + invoice.index + " of " + invoice.count : "this invoice";
        if (!window.confirm("Post " + label + " to the database? After posting it can no longer be changed here.")) {
            return;
        }
        state.posting = true;
        updatePostButton();
        try {
            await postToDatabase(state.data.page);
            var data = await invoiceView(state.data.page);
            state.invoiceRequestId++;
            applyInvoiceData(data);
            App.toast({
                type: "success",
                title: "Posted to database",
                message: data.posting.staging_id ? "Staging ID " + data.posting.staging_id : "",
                timeout: 3500
            });
        } catch (error) {
            App.showMessage(reviewMessage, "error", error.message);
            App.toast({ type: "error", title: "Not posted", message: error.message });
            await loadInvoiceData(state.currentPage);   // Shows the stored error; the invoice stays "saved".
        } finally {
            state.posting = false;
            updatePostButton();
        }
    }

    /** Post every saved invoice of the document, one after another, and report the result. */
    async function postAllSaved() {
        if (state.postingAll || state.posting) {
            return;
        }
        if (state.dirty) {
            App.toast({ type: "info", title: "Unsaved changes", message: "Save or undo the changes on this invoice first." });
            return;
        }
        var pages = savedInvoicePages();
        var count = pages.length;
        if (!count) {
            return;
        }
        if (!window.confirm(count + (count === 1 ? " saved invoice" : " saved invoices") +
                " will be posted to the database. After posting they can no longer be changed here. Continue?")) {
            return;
        }
        state.postingAll = true;
        state.posting = true;
        postAllButton.disabled = true;
        updatePostButton();
        App.clearMessage(reviewMessage);
        var posted = 0;
        var failures = [];
        for (var i = 0; i < count; i++) {
            postAllLabel.textContent = "Posting " + (i + 1) + " of " + count + "…";
            try {
                await postToDatabase(pages[i]);
                posted++;
            } catch (error) {
                failures.push({ page: pages[i], message: error.message });
                if (error.status === 503) {
                    break;   // The database cannot be reached: the rest would fail the same way.
                }
            }
        }
        state.postingAll = false;
        state.posting = false;
        await loadInvoiceData(state.currentPage);

        if (!failures.length) {
            App.toast({ type: "success", title: posted + " posted to database", timeout: 3500 });
            return;
        }
        var skipped = count - posted - failures.length;
        App.toast({
            type: posted ? "warning" : "error",
            title: posted + " posted, " + failures.length + " failed" + (skipped ? ", " + skipped + " not tried" : ""),
            message: failures[0].message
        });
        var shown = failures.slice(0, 5).map(function (failure) {
            return "Page " + failure.page + ": " + failure.message;
        });
        if (failures.length > 5) {
            shown.push("…and " + (failures.length - 5) + " more.");
        }
        App.showMessage(reviewMessage, "error", "Not posted. " + shown.join(" "));
    }

    /* =====================================================================
       9. Pages, viewer and OCR text
       ===================================================================== */

    /** Draw the page thumbnails on the left. */
    function renderThumbnails() {
        pageList.textContent = "";
        state.pages.forEach(function (page) {
            var item = App.el("li");
            var button = App.el("button", "thumb");
            button.type = "button";
            button.setAttribute("data-page-number", String(page.page_number));
            button.setAttribute("aria-label", "Page " + page.page_number);

            var frame = App.el("span", "thumb__image");
            var image = App.el("img");
            image.loading = "lazy";
            image.alt = "";
            image.src = App.url(page.image_url);
            frame.appendChild(image);

            var footer = App.el("span", "thumb__footer");
            footer.appendChild(App.el("span", "thumb__dot"));
            footer.appendChild(App.el("span", null, String(page.page_number)));

            button.appendChild(frame);
            button.appendChild(footer);
            item.appendChild(button);
            pageList.appendChild(item);
        });
        updateThumbnailStates();
    }

    /** Colour the dot of every thumbnail by its OCR state and mark the open page. */
    function updateThumbnailStates() {
        pageList.querySelectorAll(".thumb").forEach(function (button) {
            var number = Number(button.getAttribute("data-page-number"));
            var pageState = state.pages[number - 1].ocr_status;
            if (pageState === "pending" && state.document.ocr.status === "running" && number === state.document.ocr.done + 1) {
                pageState = "running";   // the page OCR is reading right now
            }
            button.querySelector(".thumb__dot").className = "thumb__dot is-" + pageState;
            button.title = "Page " + number + " · " + App.statusLabel(pageState);
            var active = number === state.currentPage;
            button.classList.toggle("is-active", active);
            if (active) {
                button.setAttribute("aria-current", "page");
            } else {
                button.removeAttribute("aria-current");
            }
        });
    }

    /** The page number in the address (#page=3). */
    function pageFromHash() {
        var match = /^#page=([0-9]+)$/.exec(window.location.hash);
        return match ? Number(match[1]) : null;
    }

    /** Show a page: its picture and its OCR text. */
    function selectPage(pageNumber) {
        var page = state.pages[pageNumber - 1];
        if (!page) {
            return;
        }
        state.currentPage = pageNumber;
        updateThumbnailStates();
        var activeThumb = pageList.querySelector('.thumb[data-page-number="' + pageNumber + '"]');
        if (activeThumb) {
            scrollIntoContainer(pageList.parentElement, activeThumb);
        }
        window.history.replaceState(null, "", "#page=" + pageNumber);
        pageTitle.textContent = "Page " + pageNumber + " of " + state.pages.length;
        prevPageButton.disabled = pageNumber <= 1;
        nextPageButton.disabled = pageNumber >= state.pages.length;
        syncFormWithPage();
        loadPageImage(page);
        loadPageOcr(pageNumber);
    }

    /** Load the page picture into the viewer. */
    function loadPageImage(page) {
        var source = App.url(page.image_url);
        pageImageMessage.hidden = true;
        viewerPage.hidden = false;
        if (pageImage.getAttribute("src") === source && pageImage.complete && pageImage.naturalWidth) {
            state.naturalWidth = pageImage.naturalWidth;   // Already shown.
            state.naturalHeight = pageImage.naturalHeight;
            applyZoom();
            return;
        }
        state.naturalWidth = 0;    // The size is known when the new picture has loaded.
        state.naturalHeight = 0;
        viewerPage.classList.add("is-loading");
        pageLoading.hidden = false;
        pageImage.alt = "Page " + page.page_number + " of " + state.document.original_filename;
        pageImage.src = source;
        viewerCanvas.scrollTop = 0;
    }

    /** The zoom at which the whole page fits into the viewer. */
    function fitScale() {
        var style = window.getComputedStyle(viewerCanvas);
        var width = viewerCanvas.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        var height = viewerCanvas.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
        var scale = width / (state.naturalWidth || 1);
        // On small screens the viewer grows with the page, so only the width counts there.
        if (state.naturalHeight && height > 200 && window.matchMedia("(min-width: 1001px)").matches) {
            scale = Math.min(scale, height / state.naturalHeight);
        }
        return clamp(scale, ZOOM_MIN, ZOOM_MAX);
    }

    /** Apply the zoom to the page picture (the text boxes follow it). */
    function applyZoom() {
        if (!state.naturalWidth) {
            return;
        }
        if (state.zoomMode === "fit") {
            state.scale = fitScale();
        }
        viewerPage.style.width = Math.round(state.naturalWidth * state.scale) + "px";
        var percent = Math.round(state.scale * 100) + "%";
        zoomFitButton.textContent = state.zoomMode === "fit" ? "Fit" : percent;
        zoomFitButton.title = state.zoomMode === "fit" ? "Fitted to page (" + percent + ")" : "Fit to page (0)";
        zoomOutButton.disabled = state.scale <= ZOOM_MIN;
        zoomInButton.disabled = state.scale >= ZOOM_MAX;
    }

    /** Zoom in or out. */
    function zoomBy(factor) {
        state.zoomMode = "manual";
        state.scale = clamp(state.scale * factor, ZOOM_MIN, ZOOM_MAX);
        applyZoom();
    }

    /** Zoom so that the whole page fits. */
    function zoomToFit() {
        state.zoomMode = "fit";
        applyZoom();
    }

    /** Load the OCR text of a page into the OCR tab and onto the page picture. */
    async function loadPageOcr(pageNumber) {
        var requestId = ++state.pageRequestId;
        state.result = null;
        renderOcrLoading();
        var ocr = await fetchPageText(pageNumber);
        if (requestId !== state.pageRequestId) {
            return;   // Another page was opened meanwhile.
        }
        renderOcrResult(ocr);
    }

    /** Empty the OCR tab. */
    function resetOcrPanel() {
        ocrDetails.hidden = true;
        ocrMessage.hidden = true;
        copyButton.hidden = true;
        ocrStatusBadge.textContent = "";
        ocrLines.textContent = "";
        ocrOverlay.textContent = "";
    }

    /** Grey placeholder lines while the OCR text loads. */
    function renderOcrLoading() {
        resetOcrPanel();
        var skeleton = App.el("li", "ocr-skeleton");
        for (var index = 0; index < 5; index += 1) {
            var bar = App.el("span", "skeleton skeleton--line");
            bar.style.width = (92 - index * 11) + "%";
            skeleton.appendChild(bar);
        }
        ocrLines.appendChild(skeleton);
    }

    /** A message in the OCR tab (for example "no text found"). */
    function showOcrMessage(kind, text) {
        ocrMessage.className = "ocr-message" + (kind ? " is-" + kind : "");
        ocrMessage.textContent = "";
        ocrMessage.appendChild(App.icon(kind === "warning" ? "warning" : "scan"));
        ocrMessage.appendChild(App.el("span", null, text));
        ocrMessage.hidden = false;
    }

    /**
     * Show the OCR text of the page: the numbers, the clickable lines and the boxes on the picture.
     * ocr: { seconds, lines: [{ text, score, box }] } or null when the page has not been read yet.
     */
    function renderOcrResult(ocr) {
        resetOcrPanel();
        if (!ocr) {
            ocrStatusBadge.appendChild(App.createStatusBadge("pending"));
            showOcrMessage(null, "No OCR result is available for this page.");
            return;
        }
        var lines = ocr.lines;
        var total = 0;
        lines.forEach(function (line) { total += line.score; });
        var average = lines.length ? total / lines.length : null;
        state.result = {
            lines: lines,
            text: lines.map(function (line) { return line.text; }).join("\n")
        };

        ocrStatusBadge.appendChild(App.createStatusBadge(lines.length ? "completed" : "no_text"));
        App.fillFields(ocrDetails, {
            line_count: lines.length,
            average_confidence: average === null ? DASH : App.formatPercent(average),
            duration_seconds: ocr.seconds === null || ocr.seconds === undefined ? DASH : App.formatSeconds(ocr.seconds)
        });
        confidenceMeter.style.width = ((average || 0) * 100) + "%";
        confidenceMeter.classList.toggle("is-low", (average || 0) < LOW_CONFIDENCE);
        ocrDetails.hidden = false;
        if (!lines.length) {
            showOcrMessage("warning", "No text was found on this page.");
            return;
        }
        copyButton.hidden = false;
        lines.forEach(function (line, index) {
            ocrLines.appendChild(createLineItem(line, index));
        });
        renderOverlay();
        applySourceMark();
    }

    /** One clickable line in the OCR tab. */
    function createLineItem(line, index) {
        var item = App.el("li");
        var button = App.el("button", "ocr-line");
        button.type = "button";
        button.setAttribute("data-line", String(index));
        button.appendChild(App.el("span", "ocr-line__number", index + 1));
        button.appendChild(App.el("span", "ocr-line__text", line.text));
        var low = line.score < LOW_CONFIDENCE;
        var confidence = App.el("span", "ocr-line__confidence" + (low ? " is-low" : ""), App.formatPercent(line.score));
        confidence.title = low ? "Low recognition confidence - please check" : "Recognition confidence";
        button.appendChild(confidence);
        item.appendChild(button);
        return item;
    }

    /** Draw the OCR text boxes on top of the page picture. box = [left, top, right, bottom]. */
    function renderOverlay() {
        ocrOverlay.textContent = "";
        if (!state.result || !state.result.lines.length || !state.naturalWidth || !state.naturalHeight) {
            return;
        }
        ocrOverlay.setAttribute("viewBox", "0 0 " + state.naturalWidth + " " + state.naturalHeight);
        state.result.lines.forEach(function (line, index) {
            var b = line.box;
            var shape = document.createElementNS(SVG_NS, "polygon");
            shape.setAttribute("points", b[0] + "," + b[1] + " " + b[2] + "," + b[1] + " " + b[2] + "," + b[3] + " " + b[0] + "," + b[3]);
            shape.setAttribute("class", "ocr-box" + (line.score < LOW_CONFIDENCE ? " is-low" : ""));
            shape.setAttribute("data-line", String(index));
            var title = document.createElementNS(SVG_NS, "title");
            title.textContent = line.text + " (" + App.formatPercent(line.score) + ")";
            shape.appendChild(title);
            ocrOverlay.appendChild(shape);
        });
        ocrOverlay.classList.toggle("is-hidden", !overlayToggle.checked);
    }

    /** Scroll the viewer so the box is in the middle (only when it is not visible). */
    function centerBoxInViewer(box) {
        var outer = viewerCanvas.getBoundingClientRect();
        var inner = box.getBoundingClientRect();
        var visible = inner.top >= outer.top && inner.bottom <= outer.bottom && inner.left >= outer.left && inner.right <= outer.right;
        if (!visible) {
            viewerCanvas.scrollBy({
                top: inner.top + inner.height / 2 - (outer.top + outer.height / 2),
                left: inner.left + inner.width / 2 - (outer.left + outer.width / 2),
                behavior: "smooth"
            });
        }
    }

    /** Highlight one OCR line on the page and in the OCR tab. reveal: "box", "line" or null. */
    function highlightLine(index, reveal) {
        ocrOverlay.querySelectorAll(".is-highlighted").forEach(function (shape) { shape.classList.remove("is-highlighted"); });
        ocrLines.querySelectorAll(".is-highlighted").forEach(function (line) { line.classList.remove("is-highlighted"); });
        if (index === null) {
            return;
        }
        var box = ocrOverlay.querySelector('[data-line="' + index + '"]');
        var line = ocrLines.querySelector('.ocr-line[data-line="' + index + '"]');
        if (box) {
            box.classList.add("is-highlighted");
        }
        if (line) {
            line.classList.add("is-highlighted");
        }
        if (reveal === "box" && box && overlayToggle.checked) {
            centerBoxInViewer(box);
        }
        if (reveal === "line" && line && !panelOcr.hidden) {
            scrollIntoContainer(formScroll, line);
        }
    }

    /** Copy the OCR text of the page. */
    async function copyPageText() {
        if (!state.result || !state.result.text) {
            return;
        }
        if (await App.copyText(state.result.text)) {
            App.toast({ type: "success", title: "Text copied", message: "Page " + state.currentPage + " · " + state.result.lines.length + " line(s)", timeout: 2500 });
        } else {
            App.toast({ type: "error", title: "Copy failed", message: "Select the text in the list and copy it." });
        }
    }

    /** Switch between the "Invoice details" and "OCR text" tabs. */
    function switchTab(name, moveFocus) {
        var showDetails = name === "details";
        tabDetails.setAttribute("aria-selected", String(showDetails));
        tabOcr.setAttribute("aria-selected", String(!showDetails));
        tabDetails.tabIndex = showDetails ? 0 : -1;
        tabOcr.tabIndex = showDetails ? -1 : 0;
        panelDetails.hidden = !showDetails;
        panelOcr.hidden = showDetails;
        if (moveFocus) {
            (showDetails ? tabDetails : tabOcr).focus();
        }
    }

    /* =====================================================================
       10. OCR progress and the divider
       ===================================================================== */

    function isOcrRunning() {
        var status = state.document.ocr.status;
        return status === "queued" || status === "running";
    }

    /** The banner above the form: OCR running, not started, or failed. */
    function updateOcrBanner() {
        if (!state.document) {
            return;
        }
        var ocr = state.document.ocr;
        var remaining = ocr.total - ocr.done;
        ocrBannerText.textContent = "";
        runOcrButton.hidden = true;
        if (isOcrRunning()) {
            ocrBannerText.appendChild(App.el("span", "spinner"));
            ocrBannerText.appendChild(document.createTextNode(" Reading the invoice: " + ocr.done + " of " + ocr.total + " page(s) finished"));
            ocrBanner.hidden = false;
        } else if (remaining > 0) {
            var failed = ocr.status === "failed";
            ocrBannerText.textContent = failed
                ? remaining + " page(s) could not be read. OCR failed. Check the server log."
                : "OCR has not been run for this invoice yet. Run it to fill the form automatically, or enter the values yourself.";
            runOcrLabel.textContent = failed ? "Retry failed pages" : "Run OCR";
            runOcrButton.hidden = false;
            ocrBanner.hidden = false;
        } else {
            ocrBanner.hidden = true;
        }
    }

    /** Start OCR for this document. */
    async function runOcr() {
        runOcrButton.disabled = true;
        App.clearMessage(reviewMessage);
        try {
            await App.apiRequest(documentUrl("/ocr"), { method: "POST" });
            App.toast({ type: "info", title: "OCR started", message: "Pages are read one after another.", timeout: 3000 });
            startPolling();
        } catch (error) {
            App.showMessage(reviewMessage, "error", error.message);
        } finally {
            runOcrButton.disabled = false;
        }
    }

    /** Ask the server for the OCR progress every few seconds. */
    function startPolling() {
        if (!state.polling) {
            state.polling = true;
            pollOcrStatus();
        }
    }

    async function pollOcrStatus() {
        var ocr;
        try {
            ocr = await fetchOcrState();
        } catch (error) {
            state.polling = false;
            App.showMessage(reviewMessage, "error", error.message);
            return;
        }
        var current = state.pages[state.currentPage - 1];
        var before = current ? current.ocr_status : null;
        state.pages.forEach(function (page) {
            page.ocr_status = pageOcrStatus(ocr, page.page_number);
        });
        state.document.ocr = ocr;
        updateThumbnailStates();
        updateOcrBanner();
        if (current && current.ocr_status !== before) {
            loadPageOcr(state.currentPage);
            if (!state.dirty) {
                loadInvoiceData(state.currentPage);   // The open page was just read: fill the form.
            }
        }
        if (isOcrRunning()) {
            window.setTimeout(pollOcrStatus, POLL_INTERVAL_MS);
            return;
        }
        state.polling = false;
        if (ocr.status === "failed") {
            App.toast({ type: "error", title: "OCR failed", message: "OCR failed. Check the server log." });
        } else if (state.dirty) {
            App.toast({ type: "info", title: "OCR finished", message: "Your unsaved changes were kept. Use Re-read invoice to fill the form from the new text." });
        } else {
            await loadInvoiceData(state.currentPage);
            App.toast({ type: "success", title: "Invoice read", message: "Check the autofilled values and correct anything that is wrong." });
        }
    }

    /** Set the width of the left side (the page viewer). */
    function setLeftWidth(pixels) {
        var total = workspace.getBoundingClientRect().width;
        var width = clamp(pixels, SPLIT_MIN_LEFT, Math.max(SPLIT_MIN_LEFT, total - SPLIT_MIN_RIGHT - 10));
        workspace.style.setProperty("--left-width", Math.round(width) + "px");
        if (state.zoomMode === "fit") {
            applyZoom();
        }
        return width;
    }

    /** Use the panel width and table columns the user chose last time. */
    function restoreLayout() {
        var saved = Number(storageGet("reviewLeftWidth"));
        if (saved && window.matchMedia("(min-width: 1001px)").matches) {
            setLeftWidth(saved);
        }
        try {
            var columns = JSON.parse(storageGet("reviewColumns") || "{}");
            Object.keys(state.columns).forEach(function (key) {
                if (typeof columns[key] === "boolean") {
                    state.columns[key] = columns[key];
                }
            });
        } catch (error) { /* Keep the default columns. */ }
        applyColumnVisibility();
    }

    /* =====================================================================
       Events
       ===================================================================== */

    // Document list: search, delete, open
    searchInput.addEventListener("input", renderDocumentList);
    documentTableBody.addEventListener("click", function (event) {
        var deleteButton = event.target.closest("[data-delete-id]");
        if (deleteButton) {
            deleteDocument(deleteButton.getAttribute("data-delete-id"), deleteButton);
            return;
        }
        var row = event.target.closest(".doc-row");
        if (row && !event.target.closest("a")) {
            window.location.href = row.getAttribute("data-href");
        }
    });

    // Form fields
    bindFields();
    FIELD_KEYS.forEach(function (key) {
        var field = fields[key];
        field.input.addEventListener("input", function () {
            clearFieldError(key);
            resetNote(key);
            updateClearButton(key);
            setDirty(true);
        });
        field.input.addEventListener("change", function () {
            if (key === "currency") {
                setCurrency(field.input.value);
            }
            clearFieldError(key);
            resetNote(key);
            setDirty(true);
        });
        field.input.addEventListener("blur", function () {
            if (field.def.kind === "amount") {
                var result = readField(key);
                if (!result.error) {
                    field.input.value = formatMoney(result.value);
                }
            }
            resetNote(key);
        });
        if (field.clear) {
            field.clear.addEventListener("click", function () {
                field.input.value = "";
                clearFieldError(key);
                updateClearButton(key);
                resetNote(key);
                setDirty(true);
                field.input.focus();
            });
        }
    });
    invoiceForm.addEventListener("submit", function (event) { event.preventDefault(); });

    // Selecting a field or a table cell (for click-to-fill)
    document.addEventListener("focusin", function (event) {
        if (event.target.matches && event.target.matches(".field input, .field select, .cell-input")) {
            setActiveInput(event.target);
        }
    });

    // Line items
    lineBody.addEventListener("input", function (event) {
        var input = event.target;
        if (input.hasAttribute("data-col")) {
            state.lines[Number(input.getAttribute("data-row"))][input.getAttribute("data-col")] = input.value;
            input.classList.remove("is-invalid");
            setDirty(true);
        }
    });
    lineBody.addEventListener("focusout", function (event) {
        var input = event.target;
        var key = input.getAttribute && input.getAttribute("data-col");
        if (key && COLUMNS[key].money) {
            var number = parseNumber(input.value, true);
            if (number !== null) {
                input.value = formatMoney(number);
                state.lines[Number(input.getAttribute("data-row"))][key] = number;
            }
        }
    });
    lineBody.addEventListener("change", function (event) {
        var box = event.target;
        if (box.hasAttribute("data-select")) {
            state.lines[Number(box.getAttribute("data-select"))].selected = box.checked;
            box.closest("tr").classList.toggle("is-selected", box.checked);
            updateLineSelection();
        }
    });
    lineSelectAll.addEventListener("change", function () {
        state.lines.forEach(function (line) { line.selected = lineSelectAll.checked; });
        lineBody.querySelectorAll("[data-select]").forEach(function (box) {
            box.checked = lineSelectAll.checked;
            box.closest("tr").classList.toggle("is-selected", lineSelectAll.checked);
        });
        updateLineSelection();
    });
    addLineButton.addEventListener("click", addLine);
    deleteLinesButton.addEventListener("click", deleteSelectedLines);
    editColumnsButton.addEventListener("click", function (event) {
        event.stopPropagation();
        toggleColumnMenu(columnMenu.hidden);
    });
    columnMenu.addEventListener("click", function (event) { event.stopPropagation(); });
    columnMenu.addEventListener("change", function (event) {
        var name = event.target.getAttribute("data-column-toggle");
        if (name) {
            state.columns[name] = event.target.checked;
            applyColumnVisibility();
            storageSet("reviewColumns", JSON.stringify(state.columns));
        }
    });
    document.addEventListener("click", function () { toggleColumnMenu(false); });

    // Save, re-read, post, OCR
    saveDraftButton.addEventListener("click", function () { save("draft"); });
    saveChangesButton.addEventListener("click", function () { save("saved"); });
    postButton.addEventListener("click", postInvoice);
    postAllButton.addEventListener("click", postAllSaved);
    reextractButton.addEventListener("click", reextract);
    runOcrButton.addEventListener("click", runOcr);

    // Tabs
    tabDetails.addEventListener("click", function () { switchTab("details", false); });
    tabOcr.addEventListener("click", function () { switchTab("ocr", false); });
    [tabDetails, tabOcr].forEach(function (tab) {
        tab.addEventListener("keydown", function (event) {
            if ((event.key === "ArrowLeft" || event.key === "ArrowRight") && !tabOcr.hidden) {
                event.preventDefault();
                switchTab(panelDetails.hidden ? "details" : "ocr", true);
            }
        });
    });
    copyButton.addEventListener("click", copyPageText);

    // Pages
    pageList.addEventListener("click", function (event) {
        var button = event.target.closest(".thumb");
        if (button) {
            goToPage(Number(button.getAttribute("data-page-number")));
        }
    });
    prevPageButton.addEventListener("click", function () { goToPage(state.currentPage - 1); });
    nextPageButton.addEventListener("click", function () { goToPage(state.currentPage + 1); });

    pageImage.addEventListener("load", function () {
        viewerPage.classList.remove("is-loading");
        pageLoading.hidden = true;
        state.naturalWidth = pageImage.naturalWidth;
        state.naturalHeight = pageImage.naturalHeight;
        applyZoom();
        if (state.result && !ocrOverlay.childNodes.length) {
            renderOverlay();
            applySourceMark();
        }
    });
    pageImage.addEventListener("error", function () {
        viewerPage.classList.remove("is-loading");
        pageLoading.hidden = true;
        viewerPage.hidden = true;
        pageImageMessage.hidden = false;
        pageImageMessage.textContent = "The page image could not be loaded.";
    });

    // Zoom and text boxes
    zoomInButton.addEventListener("click", function () { zoomBy(ZOOM_STEP); });
    zoomOutButton.addEventListener("click", function () { zoomBy(1 / ZOOM_STEP); });
    zoomFitButton.addEventListener("click", zoomToFit);
    overlayToggle.addEventListener("change", function () {
        ocrOverlay.classList.toggle("is-hidden", !overlayToggle.checked);
    });
    window.addEventListener("resize", function () {
        if (state.zoomMode === "fit") {
            applyZoom();
        }
    });

    // Boxes on the page: hover highlights the line, click fills the selected field
    ocrOverlay.addEventListener("mousedown", function (event) {
        if (event.target.closest("[data-line]")) {
            event.preventDefault();   // Keep the selected field focused.
        }
    });
    ocrOverlay.addEventListener("mouseover", function (event) {
        var box = event.target.closest("[data-line]");
        if (box) {
            highlightLine(Number(box.getAttribute("data-line")), null);
        }
    });
    ocrOverlay.addEventListener("mouseout", function (event) {
        var next = event.relatedTarget;
        if (!next || !next.closest || !next.closest(".ocr-box")) {
            highlightLine(null);
        }
    });
    ocrOverlay.addEventListener("click", function (event) {
        var box = event.target.closest("[data-line]");
        if (!box || !state.result) {
            return;
        }
        var index = Number(box.getAttribute("data-line"));
        if (isFillable(describeInput(state.activeInput))) {
            fillFromLine(state.result.lines[index], index);
        } else {
            highlightLine(index, "line");
        }
    });

    // Lines in the OCR tab
    ocrLines.addEventListener("mouseover", function (event) {
        var line = event.target.closest(".ocr-line");
        if (line) {
            highlightLine(Number(line.getAttribute("data-line")), null);
        }
    });
    ocrLines.addEventListener("mouseleave", function () { highlightLine(null); });
    ocrLines.addEventListener("click", function (event) {
        var line = event.target.closest(".ocr-line");
        if (!line || !state.result) {
            return;
        }
        var index = Number(line.getAttribute("data-line"));
        if (isFillable(describeInput(state.activeInput))) {
            fillFromLine(state.result.lines[index], index);
        } else {
            highlightLine(index, "box");
        }
    });

    // Divider between the page and the form: drag it, or use the arrow keys
    splitter.addEventListener("pointerdown", function (event) {
        event.preventDefault();
        splitter.setPointerCapture(event.pointerId);
        splitter.classList.add("is-dragging");
        document.body.classList.add("is-resizing");
    });
    splitter.addEventListener("pointermove", function (event) {
        if (splitter.classList.contains("is-dragging")) {
            setLeftWidth(event.clientX - workspace.getBoundingClientRect().left);
        }
    });
    function endResize() {
        if (!splitter.classList.contains("is-dragging")) {
            return;
        }
        splitter.classList.remove("is-dragging");
        document.body.classList.remove("is-resizing");
        var width = parseFloat(getComputedStyle(workspace).getPropertyValue("--left-width"));
        if (width) {
            storageSet("reviewLeftWidth", String(Math.round(width)));
        }
    }
    splitter.addEventListener("pointerup", endResize);
    splitter.addEventListener("pointercancel", endResize);
    splitter.addEventListener("keydown", function (event) {
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") {
            return;
        }
        event.preventDefault();
        var current = viewerCanvas.closest(".viewer-pane").getBoundingClientRect().width;
        var width = setLeftWidth(current + (event.key === "ArrowRight" ? 24 : -24));
        storageSet("reviewLeftWidth", String(Math.round(width)));
    });

    // Leaving with unsaved changes
    window.addEventListener("beforeunload", function (event) {
        if (state.dirty) {
            event.preventDefault();
            event.returnValue = "";
        }
    });
    reviewSection.addEventListener("click", function (event) {
        var link = event.target.closest("a[href]");
        if (link && state.dirty && !window.confirm("You have unsaved changes. Leave without saving?")) {
            event.preventDefault();
        }
    });

    // Keys: arrows / Page Up / Page Down change the page, + - 0 zoom, Esc unselects the field
    document.addEventListener("keydown", function (event) {
        if (!state.pages.length || event.altKey || event.ctrlKey || event.metaKey) {
            return;
        }
        if (event.key === "Escape" && state.activeInput) {
            var active = state.activeInput;
            clearActiveInput();
            active.blur();
            return;
        }
        var role = event.target.getAttribute && event.target.getAttribute("role");
        if (App.isTypingTarget(event.target) || role === "tab" || role === "separator") {
            return;
        }
        var key = event.key;
        if ((key === "ArrowLeft" || key === "PageUp") && state.currentPage > 1) {
            event.preventDefault();
            goToPage(state.currentPage - 1);
        } else if ((key === "ArrowRight" || key === "PageDown") && state.currentPage < state.pages.length) {
            event.preventDefault();
            goToPage(state.currentPage + 1);
        } else if (key === "+" || key === "=") {
            zoomBy(ZOOM_STEP);
        } else if (key === "-") {
            zoomBy(1 / ZOOM_STEP);
        } else if (key === "0") {
            zoomToFit();
        }
    });

    // Start
    updateHint();
    if (documentId) {
        loadDocument();
    } else {
        loadDocumentList();
    }
})();
