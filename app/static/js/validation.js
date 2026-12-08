(function () {
    "use strict";

    /* ---------------- Page state and small helpers ---------------- */

    var root = document.getElementById("matching-root");
    var invoiceId = root.getAttribute("data-invoice-id");
    // "P" = PO Matching, "O" = Others (no PO, PO line or GRN on the page)
    var IS_PO_MATCHING = root.getAttribute("data-match-type") !== "O";
    var currentInvoice = null;
    var allInvoices = [];

    function byId(id) {
        return document.getElementById(id);
    }

    function money(number) {
        if (number === null || number === undefined) {
            return "-";
        }
        return Number(number).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function showValue(field, value) {
        if (value === null || value === undefined || value === "") {
            return "";
        }
        return field.money ? money(value) : String(value);
    }

    function digitsOnly(text) {
        return String(text || "").replace(/[^0-9]/g, "");
    }

    function plainName(text) {
        return String(text || "").trim().replace(/\s+/g, " ").toLowerCase();
    }

    function textOf(value) {
        if (value === null || value === undefined) {
            return "";
        }
        return String(value);
    }

    function findItem(list, key, value) {
        for (var i = 0; i < list.length; i++) {
            if (list[i][key] === value) {
                return list[i];
            }
        }
        return null;
    }

    function findRow(invoice, key) {
        return findItem(invoice.header, "key", key);
    }

    function findLineColumn(key) {
        return findItem(LINE_COLUMNS, "key", key);
    }

    function toNumber(value) {
        var text = textOf(value).replace(/,/g, "").trim();
        if (text === "" || isNaN(Number(text))) {
            return null;
        }
        return Number(text);
    }

    var RESULT_TEXT = { ok: "OK", stop: "Stop" };
    var RESULT_ICON = { ok: "check", stop: "x" };

    function resultBadge(state, text) {
        var badge = App.el("span", "result result--" + state);
        badge.appendChild(App.icon(RESULT_ICON[state], "icon--sm"));
        badge.appendChild(App.el("span", null, text || RESULT_TEXT[state]));
        return badge;
    }

    function showError(error) {
        App.showMessage(byId("matching-message"), "error", error.message);
        App.toast({ type: "error", title: error.message });
    }

    /* ---------------- 1. Columns ---------------- */

    var BATCH_LOV_COLUMNS = [{ key: "batch_name", label: "Batch Name" }];

    var SUPPLIER_LOV_COLUMNS = [
        { key: "vendor_name", label: "Supplier Name" },
        { key: "ntn", label: "NTN" },
        { key: "strn", label: "STRN" }
    ];

    var SITE_LOV_COLUMNS = [
        { key: "vendor_site_code", label: "Site" },
        { key: "address_line1", label: "Address" }
    ];

    var CURRENCY_LOV_COLUMNS = [{ key: "currency_code", label: "Currency" }];

    var PO_LOV_COLUMNS = [{ key: "po_number", label: "PO Number" }];

    var PO_LINE_LOV_COLUMNS = [
        { key: "po_line_number", label: "Line", number: true },
        { key: "item_code", label: "Item Code" },
        { key: "item_description", label: "Item Description" },
        { key: "po_uom", label: "UOM" },
        { key: "po_quantity", label: "Quantity", number: true },
        { key: "po_unit_price", label: "Price", number: true, money: true }
    ];

    var GRN_LOV_COLUMNS = [
        { key: "grn_number", label: "GRN Number" },
        { key: "grn_date", label: "Date" },
        { key: "grn_quantity", label: "Quantity", number: true },
        { key: "delivered_quantity", label: "Delivered Qty", number: true },
        { key: "billed_quantity", label: "Billed Qty", number: true },
        { key: "grn_uom", label: "UOM" }
    ];

    var ALL_HEADER_ROWS = [
        { key: "batch_name", label: "Batch Name", ebsKey: "ebs_batch_name", lovColumns: BATCH_LOV_COLUMNS },
        { key: "supplier", label: "Supplier Name", scanKey: "sc_vendor_name", ebsKey: "ebs_vendor_name",
            lovColumns: SUPPLIER_LOV_COLUMNS, compare: "supplier" },
        { key: "ntn", label: "Supplier NTN", scanKey: "sc_ntn", ebsKey: "ebs_ntn", compare: "digits" },
        { key: "strn", label: "Supplier STRN / GST No.", scanKey: "sc_strn", ebsKey: "ebs_strn", compare: "digits" },
        { key: "site", label: "Supplier Site", ebsKey: "ebs_vendor_site_code", lovColumns: SITE_LOV_COLUMNS },
        { key: "address", label: "Supplier Address", scanKey: "sc_address" },
        { key: "invoice", label: "Invoice Number", scanKey: "sc_invoice_no", ebsKey: "ebs_invoice_num", compare: "text" },
        { key: "invoice_date", label: "Invoice Date", scanKey: "sc_invoice_date", ebsKey: "ebs_invoice_date",
            compare: "text" },
        { key: "fbr_invoice", label: "FBR Invoice Number", scanKey: "sc_fbr_invoice_no", ebsKey: "ebs_fbr_invoice_no",
            compare: "text" },
        { key: "po", label: "PO Number", scanKey: "sc_po_number", ebsKey: "ebs_po_number", compare: "text", poOnly: true },
        { key: "currency", label: "Currency", scanKey: "sc_currency_code", ebsKey: "ebs_currency_code",
            lovColumns: CURRENCY_LOV_COLUMNS, compare: "text" },
        { key: "subtotal", label: "Value excl. Tax", scanKey: "sc_value_excl_tax", money: true },
        { key: "tax", label: "Sales Tax", scanKey: "sc_sales_tax", money: true },
        { key: "total", label: "Total incl. Tax", scanKey: "sc_value_incl_tax", ebsKey: "ebs_invoice_amount",
            money: true, compare: "money" },
        { key: "tax_rate", label: "Sales Tax %", scanKey: "sc_tax_rate" },
        { key: "discount", label: "Discount", scanKey: "sc_discount_amount", money: true },
        { key: "further_tax", label: "Further Tax", scanKey: "sc_further_tax", money: true },
        { key: "total_quantity", label: "Total Quantity", scanKey: "sc_quantity" }
    ];
    var HEADER_ROWS = ALL_HEADER_ROWS.filter(function (row) {
        return IS_PO_MATCHING || !row.poOnly;
    });

    var ALL_LINE_COLUMNS = [
        { key: "sc_line_no", label: "#" },
        { key: "sc_po_number", label: "PO Number", poOnly: true },
        { key: "ebs_po_number", label: "EBS PO Number", lov: "po", poOnly: true },
        { key: "ebs_po_line_number", label: "EBS PO Line Number", lov: "po_line", poOnly: true },
        { key: "sc_grn_number", label: "GRN Number", poOnly: true },
        { key: "ebs_grn_number", label: "EBS GRN Number", lov: "grn", poOnly: true },
        { key: "sc_desc", label: "Description" },
        { key: "ebs_item_description", label: "EBS Item Description", poOnly: true },
        { key: "ebs_item_code", label: "EBS Item Code", poOnly: true },
        { key: "sc_uom", label: "UOM" },
        { key: "ebs_po_uom", label: "EBS PO UOM", poOnly: true },
        { key: "ebs_po_quantity", label: "EBS PO Line Qty", number: true, poOnly: true },
        { key: "ebs_grn_quantity", label: "EBS GRN Qty", number: true, poOnly: true },
        { key: "ebs_delivered_quantity", label: "EBS Delivered Qty", number: true, poOnly: true },
        { key: "ebs_billed_quantity", label: "EBS Billed Qty", number: true, poOnly: true },
        { key: "sc_quantity", label: "Quantity", number: true },
        { key: "ebs_inv_quantity", label: "EBS Quantity", number: true, edit: true, scanKey: "sc_quantity" },
        { key: "sc_unit_price", label: "Rate", number: true, money: true },
        { key: "ebs_po_unit_price", label: "EBS Rate", number: true, edit: true, scanKey: "sc_unit_price" },
        { key: "sc_value_excl_tax", label: "Value excl. Tax", number: true, money: true },
        { key: "ebs_value_excl_tax", label: "EBS Value excl. Tax", number: true, edit: true, scanKey: "sc_value_excl_tax", red: true },
        { key: "sc_tax_rate", label: "Tax %", number: true },
        { key: "ebs_tax_rate", label: "EBS Tax %", number: true, edit: true, scanKey: "sc_tax_rate" },
        { key: "sc_sales_tax", label: "Sales Tax", number: true, money: true },
        { key: "ebs_sales_tax", label: "EBS Sales Tax", number: true, edit: true, scanKey: "sc_sales_tax" },
        { key: "sc_value_incl_tax", label: "Value incl. Tax", number: true, money: true },
        { key: "ebs_value_incl_tax", label: "EBS Value incl. Tax", number: true, edit: true, scanKey: "sc_value_incl_tax" },
        { key: "sc_hs_code", label: "HS Code" }
    ];
    var LINE_COLUMNS = ALL_LINE_COLUMNS.filter(function (column) {
        return IS_PO_MATCHING || !column.poOnly;
    });

    /* ---------------- 2. Load ---------------- */

    function prepareInvoice(invoice) {
        invoice.header = HEADER_ROWS.map(function (row) {
            var ebs = "";
            if (row.ebsKey) {
                ebs = invoice[row.ebsKey] || "";
            }
            if (row.key === "currency" && ebs === "") {
                ebs = "PKR";
            }
            var scanValue = row.scanKey ? invoice[row.scanKey] : null;
            return { key: row.key, label: row.label, scan: showValue(row, scanValue),
                scanValue: scanValue, ebs: ebs, lov: [], lovColumns: row.lovColumns, compare: row.compare };
        });
        return invoice;
    }

    async function loadInvoices() {
        var invoices = await App.apiRequest("/api/validation");
        return invoices.map(prepareInvoice);
    }

    async function loadInvoice(id) {
        var invoice = prepareInvoice(await App.apiRequest("/api/validation/" + id));
        var lists = await Promise.all([
            App.apiRequest("/api/validation/batches"),
            App.apiRequest("/api/validation/suppliers"),
            App.apiRequest("/api/validation/currencies")
        ]);
        findRow(invoice, "batch_name").lov = lists[0];
        findRow(invoice, "supplier").lov = lists[1];
        findRow(invoice, "currency").lov = lists[2];

        invoice.autoFilled = [];
        if (matchSupplier(invoice)) {
            invoice.autoFilled.push("Supplier");
        }
        await loadSites(invoice);
        if (matchSite(invoice)) {
            invoice.autoFilled.push("Site");
        }
        if (matchCurrency(invoice)) {
            invoice.autoFilled.push("Currency");
        }
        await checkPosted(invoice);

        invoice.poLinesOfPo = {};
        invoice.grnsOfPoLine = {};
        invoice.pos = [];
        if (IS_PO_MATCHING) {
            await loadPos(invoice);
        }
        await prepareLines(invoice);
        return invoice;
    }

    // Is this supplier's invoice number already in EBS? If yes, invoice.postedInvoiceId is its INVOICE_ID
    async function checkPosted(invoice) {
        invoice.postedInvoiceId = null;
        invoice.postedScId = null;
        if (isSent(invoice)) {
            return;
        }
        var supplierRow = findRow(invoice, "supplier");
        var supplier = findItem(supplierRow.lov, "vendor_name", supplierRow.ebs);
        var invoiceNum = findRow(invoice, "invoice").ebs || invoice.sc_invoice_no || "";
        if (!supplier || invoiceNum === "") {
            return;
        }
        var found = await App.apiRequest("/api/validation/posted?vendor_id=" + supplier.vendor_id +
            "&invoice_num=" + encodeURIComponent(invoiceNum));
        // The user may have changed the supplier or number while we waited: then this answer is old
        var sameNum = (findRow(invoice, "invoice").ebs || invoice.sc_invoice_no || "") === invoiceNum;
        if (supplierRow.ebs === supplier.vendor_name && sameNum) {
            invoice.postedInvoiceId = found.invoice_id;
            invoice.postedScId = found.sc_id;
        }
    }

    async function recheckPosted(invoice) {
        try {
            await checkPosted(invoice);
        } catch (error) {
            showError(error);
        }
        if (invoice === currentInvoice) {
            redrawInvoice();
        }
    }

    /* ---------------- 3. Header ---------------- */

    async function loadSites(invoice) {
        var supplierRow = findRow(invoice, "supplier");
        var siteRow = findRow(invoice, "site");
        siteRow.lov = [];
        var supplier = findItem(supplierRow.lov, "vendor_name", supplierRow.ebs);
        if (!supplier) {
            return;
        }
        var sites = await App.apiRequest("/api/validation/suppliers/" + supplier.vendor_id + "/sites");
        if (supplierRow.ebs === supplier.vendor_name) {
            siteRow.lov = sites;
            showSiteAddress(invoice);
        }
    }

    async function reloadSites(invoice) {
        var siteRow = findRow(invoice, "site");
        siteRow.loading = true;
        redrawInvoice();
        try {
            await loadSites(invoice);
        } catch (error) {
            showError(error);
        } finally {
            siteRow.loading = false;
            if (invoice === currentInvoice) {
                redrawInvoice();
            }
        }
    }

    function showSiteAddress(invoice) {
        var siteRow = findRow(invoice, "site");
        var site = findItem(siteRow.lov, "vendor_site_code", siteRow.ebs);
        findRow(invoice, "address").ebs = site ? (site.address_line1 || "") : "";
    }

    function fillFromSupplier(invoice, supplier) {
        findRow(invoice, "site").ebs = "";
        findRow(invoice, "address").ebs = "";
        findRow(invoice, "ntn").ebs = supplier ? (supplier.ntn || "") : "";
        findRow(invoice, "strn").ebs = supplier ? (supplier.strn || "") : "";
    }

    /* ---------------- 4. Header auto-match ---------------- */

    function findSupplierByNtn(suppliers, ntn) {
        var wanted = digitsOnly(ntn);
        if (wanted === "") {
            return null;
        }
        var found = [];
        suppliers.forEach(function (supplier) {
            if (digitsOnly(supplier.ntn) === wanted) {
                found.push(supplier);
            }
        });
        return found.length === 1 ? found[0] : null;
    }

    function findSupplierByName(suppliers, name) {
        var wanted = companyName(name);
        if (wanted === "") {
            return null;
        }
        var found = [];
        suppliers.forEach(function (supplier) {
            if (companyName(supplier.vendor_name) === wanted) {
                found.push(supplier);
            }
        });
        return found.length === 1 ? found[0] : null;
    }

    var COMPANY_WORDS = ["m", "s", "ms", "pvt", "private", "ltd", "limited", "co", "the"];

    function companyName(text) {
        var words = [];
        wordsOf(text).forEach(function (word) {
            if (COMPANY_WORDS.indexOf(word) === -1) {
                words.push(word);
            }
        });
        return words.join(" ");
    }

    function matchSupplier(invoice) {
        var supplierRow = findRow(invoice, "supplier");
        if (supplierRow.ebs !== "") {
            return false;
        }
        var supplier = findSupplierByNtn(supplierRow.lov, invoice.sc_ntn);
        if (!supplier) {
            supplier = findSupplierByName(supplierRow.lov, invoice.sc_vendor_name);
        }
        if (!supplier) {
            return false;
        }
        supplierRow.ebs = supplier.vendor_name;
        fillFromSupplier(invoice, supplier);
        return true;
    }

    function matchSite(invoice) {
        var siteRow = findRow(invoice, "site");
        if (siteRow.ebs !== "" || siteRow.lov.length !== 1) {
            return false;
        }
        siteRow.ebs = siteRow.lov[0].vendor_site_code;
        showSiteAddress(invoice);
        return true;
    }

    function matchCurrency(invoice) {
        var currencyRow = findRow(invoice, "currency");
        var scanned = String(invoice.sc_currency_code || "").trim().toUpperCase();
        if (invoice.ebs_currency_code || scanned === "" || scanned === currencyRow.ebs) {
            return false;
        }
        if (!findItem(currencyRow.lov, "currency_code", scanned)) {
            return false;
        }
        currencyRow.ebs = scanned;
        return true;
    }

    /* ---------------- 5. Lines ---------------- */

    function chosenSupplierAndSite(invoice) {
        var supplierRow = findRow(invoice, "supplier");
        var siteRow = findRow(invoice, "site");
        var supplier = findItem(supplierRow.lov, "vendor_name", supplierRow.ebs);
        var site = findItem(siteRow.lov, "vendor_site_code", siteRow.ebs);
        if (!supplier || !site) {
            return null;
        }
        return { vendorId: supplier.vendor_id, vendorSiteId: site.vendor_site_id };
    }

    async function loadPos(invoice) {
        invoice.pos = [];
        var ids = chosenSupplierAndSite(invoice);
        if (ids) {
            invoice.pos = await App.apiRequest("/api/validation/pos?vendor_id=" + ids.vendorId +
                "&vendor_site_id=" + ids.vendorSiteId);
        }
    }

    async function loadPoLines(invoice, poHeaderId) {
        if (!invoice.poLinesOfPo[poHeaderId]) {
            invoice.poLinesOfPo[poHeaderId] = await App.apiRequest("/api/validation/pos/" + poHeaderId + "/lines");
        }
        return invoice.poLinesOfPo[poHeaderId];
    }

    async function loadGrns(invoice, poHeaderId, poLineId) {
        if (!invoice.grnsOfPoLine[poLineId]) {
            invoice.grnsOfPoLine[poLineId] = await App.apiRequest("/api/validation/pos/" + poHeaderId +
                "/lines/" + poLineId + "/grns");
        }
        return invoice.grnsOfPoLine[poLineId];
    }

    async function prepareLines(invoice) {
        for (var i = 0; i < invoice.lines.length; i++) {
            var line = invoice.lines[i];
            addLovRows(invoice, line);
            if (!IS_PO_MATCHING) {
                continue;
            }
            await showSavedChoices(invoice, line);
            await fillPoFromScan(invoice, line);
            await matchPoLine(invoice, line);
        }
    }

    function addLovRows(invoice, line) {
        line.poRow = { key: "po", label: "EBS PO Number, line " + line.sc_line_no,
            ebs: String(line.ebs_po_number || ""), lov: invoice.pos, lovColumns: PO_LOV_COLUMNS, line: line };
        line.poLineRow = { key: "po_line", label: "EBS PO Line Number, line " + line.sc_line_no,
            ebs: "", lov: [], lovColumns: PO_LINE_LOV_COLUMNS, valueKey: "po_line_number", line: line };
        line.grnRow = { key: "grn", label: "EBS GRN Number, line " + line.sc_line_no,
            ebs: String(line.ebs_grn_number || ""), lov: [], lovColumns: GRN_LOV_COLUMNS, line: line };
    }

    async function showSavedChoices(invoice, line) {
        if (line.ebs_po_header_id && line.ebs_po_line_id) {
            line.grnRow.lov = await loadGrns(invoice, line.ebs_po_header_id, line.ebs_po_line_id);
            matchGrn(line);
        }
        showPoLineDetails(line, null);
        if (!line.ebs_po_header_id) {
            return;
        }
        line.poLineRow.lov = await loadPoLines(invoice, line.ebs_po_header_id);
        var poLine = findItem(line.poLineRow.lov, "po_line_id", line.ebs_po_line_id);
        if (poLine) {
            showPoLineDetails(line, poLine);
            line.poLineRow.ebs = String(poLine.po_line_number);
        }
    }

    function showPoLineDetails(line, poLine) {
        line.ebs_item_code = poLine ? (poLine.item_code || "") : "";
        line.ebs_item_description = poLine ? (poLine.item_description || "") : "";
        line.ebs_po_quantity = poLine ? poLine.po_quantity : null;
        line.ebs_po_line_price = poLine ? poLine.po_unit_price : null;
    }

    function wordsOf(text) {
        var words = [];
        String(text || "").toLowerCase().split(/[^a-z0-9]+/).forEach(function (word) {
            if (word !== "") {
                words.push(word);
            }
        });
        return words;
    }

    function hasAllWords(text, words) {
        var textWords = wordsOf(text);
        for (var i = 0; i < words.length; i++) {
            if (textWords.indexOf(words[i]) === -1) {
                return false;
            }
        }
        return true;
    }

    async function matchPoLineByGrn(invoice, line) {
        var scanned = String(line.sc_grn_number || "").trim();
        if (scanned === "") {
            return false;
        }
        var found = await App.apiRequest("/api/validation/pos/" + line.ebs_po_header_id +
            "/grns?receipt_num=" + encodeURIComponent(scanned));
        if (found.length !== 1) {
            return false;
        }
        var poLine = findItem(line.poLineRow.lov, "po_line_id", found[0].po_line_id);
        if (!poLine) {
            return false;
        }
        fillFromPoLine(line, poLine);
        line.grnRow.lov = await loadGrns(invoice, line.ebs_po_header_id, poLine.po_line_id);
        matchGrn(line);
        return true;
    }

    async function matchPoLine(invoice, line) {
        if (!line.ebs_po_header_id || line.ebs_po_line_id) {
            return;
        }
        if (await matchPoLineByGrn(invoice, line)) {
            return;
        }
        var scanWords = wordsOf(line.sc_desc);
        if (scanWords.length === 0) {
            return;
        }
        var found = [];
        line.poLineRow.lov.forEach(function (poLine) {
            if (hasAllWords(poLine.item_description, scanWords)) {
                found.push(poLine);
            }
        });
        if (found.length !== 1) {
            return;
        }
        fillFromPoLine(line, found[0]);
        line.grnRow.lov = await loadGrns(invoice, line.ebs_po_header_id, found[0].po_line_id);
        matchGrn(line);
    }

    function matchGrn(line) {
        if (!line.ebs_po_line_id || line.ebs_rcv_transaction_id) {
            return;
        }
        var scanned = String(line.sc_grn_number || "").trim();
        var quantity = Number(line.sc_quantity);
        var sameNumber = [];
        var sameQuantity = [];
        for (var i = 0; i < line.grnRow.lov.length; i++) {
            var grn = line.grnRow.lov[i];
            if (scanned !== "" && String(grn.grn_number) === scanned) {
                sameNumber.push(grn);
            }
            if (quantity && Number(grn.grn_quantity) === quantity) {
                sameQuantity.push(grn);
            }
        }
        if (sameNumber.length > 0) {
            fillFromGrn(line, sameNumber[0]);
        } else if (sameQuantity.length === 1) {
            fillFromGrn(line, sameQuantity[0]);
        }
    }

    function scannedPoNumber(invoice, line) {
        return String(line.sc_po_number || invoice.sc_po_number || "").trim();
    }

    async function fillPoFromScan(invoice, line) {
        var scanned = scannedPoNumber(invoice, line);
        if (line.poRow.ebs !== "" || scanned === "") {
            return;
        }
        for (var i = 0; i < invoice.pos.length; i++) {
            if (String(invoice.pos[i].po_number) === scanned) {
                fillFromPo(line, invoice.pos[i]);
                line.poLineRow.lov = await loadPoLines(invoice, invoice.pos[i].po_header_id);
                return;
            }
        }
        line.poRow.ebs = scanned;
    }

    function fillFromPo(line, po) {
        line.ebs_po_number = po ? po.po_number : null;
        line.ebs_po_header_id = po ? po.po_header_id : null;
        line.poRow.ebs = po ? String(po.po_number) : "";
        fillFromPoLine(line, null);
        line.poLineRow.lov = [];
    }

    function fillFromPoLine(line, poLine) {
        line.ebs_po_line_id = poLine ? poLine.po_line_id : null;
        line.ebs_po_line_number = poLine ? poLine.po_line_number : null;
        line.ebs_inventory_item_id = poLine ? poLine.inventory_item_id : null;
        line.ebs_po_uom = poLine ? poLine.po_uom : null;
        showPoLineDetails(line, poLine);
        line.poLineRow.ebs = poLine ? String(poLine.po_line_number) : "";
        fillFromGrn(line, null);
        line.grnRow.lov = [];
    }

    function fillFromGrn(line, grn) {
        line.ebs_grn_number = grn ? grn.grn_number : null;
        line.ebs_grn_quantity = grn ? grn.grn_quantity : null;
        line.ebs_delivered_quantity = grn ? grn.delivered_quantity : null;
        line.ebs_billed_quantity = grn ? grn.billed_quantity : null;
        line.ebs_rcv_transaction_id = grn ? grn.rcv_transaction_id : null;
        line.ebs_po_line_location_id = grn ? grn.po_line_location_id : null;
        line.grnRow.ebs = grn ? String(grn.grn_number) : "";
    }

    async function reloadPos(invoice) {
        invoice.lines.forEach(function (line) {
            fillFromPo(line, null);
            line.poRow.lov = [];
            line.poRow.loading = true;
        });
        redrawInvoice();
        try {
            await loadPos(invoice);
            for (var i = 0; i < invoice.lines.length; i++) {
                invoice.lines[i].poRow.lov = invoice.pos;
                await fillPoFromScan(invoice, invoice.lines[i]);
            }
        } catch (error) {
            showError(error);
        } finally {
            invoice.lines.forEach(function (line) {
                line.poRow.lov = invoice.pos;
                line.poRow.loading = false;
            });
            if (invoice === currentInvoice) {
                redrawInvoice();
            }
        }
    }

    async function reloadPoLines(invoice, line, poHeaderId) {
        line.poLineRow.loading = true;
        redrawInvoice();
        try {
            line.poLineRow.lov = await loadPoLines(invoice, poHeaderId);
            await matchPoLine(invoice, line);
        } catch (error) {
            showError(error);
        } finally {
            line.poLineRow.loading = false;
            if (invoice === currentInvoice) {
                redrawInvoice();
            }
        }
    }

    async function reloadGrns(invoice, line, poHeaderId, poLineId) {
        line.grnRow.loading = true;
        redrawInvoice();
        try {
            line.grnRow.lov = await loadGrns(invoice, poHeaderId, poLineId);
            matchGrn(line);
        } catch (error) {
            showError(error);
        } finally {
            line.grnRow.loading = false;
            if (invoice === currentInvoice) {
                redrawInvoice();
            }
        }
    }

    /* ---------------- 5b. Formulas ---------------- */

    var FORMULA_INPUTS = ["ebs_value_excl_tax", "ebs_tax_rate"];

    var FORMULA_OUTPUTS = ["ebs_sales_tax", "ebs_value_incl_tax"];

    function lineFormulas(line) {
        var valueExcl = toNumber(line.ebs_value_excl_tax);
        var taxRate = toNumber(line.ebs_tax_rate);
        if (valueExcl === null || taxRate === null) {
            return;
        }
        var salesTax = Math.round(valueExcl * taxRate) / 100;
        line.ebs_sales_tax = salesTax.toFixed(2);
        line.ebs_value_incl_tax = (valueExcl + salesTax).toFixed(2);
    }

    /* ---------------- 6. Checks ---------------- */

    function checkRow(invoice, row) {
        if (row.key === "invoice" && invoice.postedInvoiceId) {
            var reason = "Already posted · INVOICE_ID " + invoice.postedInvoiceId;
            if (invoice.postedScId) {
                reason += " · Scan ID " + invoice.postedScId;
            }
            return { state: "stop", badge: "Duplicate invoice", reason: reason };
        }
        var scan = row.scanValue;
        if (!row.compare || textOf(scan).trim() === "" || row.ebs === "") {
            return null;
        }
        if (row.compare === "supplier") {
            return checkSupplier(invoice, row);
        }
        if (isSameValue(row.compare, scan, row.ebs)) {
            return { state: "ok", reason: "Same as the scan" };
        }
        return { state: "stop", reason: "Scan: " + row.scan };
    }

    function checkSupplier(invoice, row) {
        var scanNtn = digitsOnly(invoice.sc_ntn);
        if (scanNtn !== "" && scanNtn === digitsOnly(findRow(invoice, "ntn").ebs)) {
            return { state: "ok", reason: "Same NTN as the scan" };
        }
        if (companyName(row.scanValue) === companyName(row.ebs)) {
            return { state: "ok", reason: "Same name as the scan" };
        }
        return { state: "stop", reason: "Name and NTN differ" };
    }

    function isSameValue(compare, scan, ebs) {
        if (compare === "digits") {
            return digitsOnly(scan) === digitsOnly(ebs);
        }
        if (compare === "money") {
            return Math.abs(Number(scan) - Number(ebs)) < 0.005;
        }
        return plainName(scan) === plainName(ebs);
    }

    function headerState(row) {
        var result = checkRow(currentInvoice, row);
        if (result) {
            return result.state === "ok" ? "match" : "mismatch";
        }
        if (row.lovColumns && row.ebs !== "") {
            for (var i = 0; i < row.lov.length; i++) {
                if (String(row.lov[i][row.lovColumns[0].key]) === row.ebs) {
                    return "match";
                }
            }
            return "mismatch";
        }
        return "";
    }

    function poState(invoice, line) {
        if (line.poRow.ebs === "") {
            return "";
        }
        if (!line.ebs_po_header_id) {
            return "mismatch";
        }
        if (String(line.ebs_po_number) === scannedPoNumber(invoice, line)) {
            return "match";
        }
        return "chosen";
    }

    function itemState(line) {
        var scanWords = wordsOf(line.sc_desc);
        if (line.poLineRow.ebs === "" || scanWords.length === 0) {
            return "";
        }
        return hasAllWords(line.ebs_item_description, scanWords) ? "match" : "mismatch";
    }

    function checkTotals(invoice) {
        var lines = 0;
        var tax = 0;
        invoice.lines.forEach(function (line) {
            lines += toNumber(line.ebs_value_excl_tax) || 0;
            tax += toNumber(line.ebs_sales_tax) || 0;
        });
        var total = lines + tax + (toNumber(invoice.sc_further_tax) || 0) - (toNumber(invoice.sc_discount_amount) || 0);
        var billTotal = toNumber(invoice.sc_value_incl_tax) || 0;

        var result = { lines: lines, tax: tax, total: total };
        if (Math.abs(total - billTotal) > 1) {
            result.state = "stop";
            result.reason = "Bill total is " + money(billTotal);
        } else {
            result.state = "ok";
            result.reason = "Same as the bill total";
        }
        return result;
    }

    /* ---------------- 7. List page ---------------- */

    async function showList() {
        allInvoices = await loadInvoices();
        byId("matching-list").hidden = false;
        byId("matching-search").addEventListener("input", renderList);
        byId("matching-rows").addEventListener("click", function (event) {
            var row = event.target.closest(".doc-row");
            if (row && !event.target.closest("a")) {
                window.location.href = row.getAttribute("data-href");
            }
        });
        renderList();
    }

    function renderList() {
        var search = byId("matching-search").value.trim().toLowerCase();
        var rows = byId("matching-rows");
        var count = 0;
        rows.textContent = "";

        allInvoices.forEach(function (invoice) {
            var text = [invoice.sc_invoice_no, invoice.sc_vendor_name, invoice.sc_po_number].join(" ").toLowerCase();
            if (search && text.indexOf(search) === -1) {
                return;
            }
            rows.appendChild(listRow(invoice));
            count++;
        });

        byId("matching-count").textContent = count + (count === 1 ? " invoice" : " invoices");
        byId("matching-empty").hidden = count > 0;
    }

    function listRow(invoice) {
        var href = App.url("/validation/" + invoice.sc_id);
        var row = App.el("tr", "doc-row");
        row.setAttribute("data-href", href);
        row.appendChild(invoiceCell(invoice, href));
        row.appendChild(App.el("td", null, invoice.sc_invoice_date || "-"));
        row.appendChild(App.el("td", null, invoice.sc_vendor_name || "-"));
        row.appendChild(App.el("td", null, invoice.sc_po_number || "-"));
        row.appendChild(App.el("td", null, invoice.sc_currency_code || "-"));
        row.appendChild(App.el("td", "doc-table__num", money(invoice.sc_value_incl_tax)));
        row.appendChild(statusCell(invoice));
        row.appendChild(openArrowCell());
        return row;
    }

    function invoiceCell(invoice, href) {
        var cell = App.el("td");
        var link = App.el("a", "doc-row__name", invoice.sc_invoice_no || "-");
        link.href = href;
        cell.appendChild(link);
        return cell;
    }

    function statusCell(invoice) {
        var cell = App.el("td", "matching-status-cell");
        if (invoice.locked_by) {
            addListBadge(cell, "needs_review", "Open by " + invoice.locked_by);
        }
        if (isSent(invoice)) {
            addListBadge(cell, ebsStatus(invoice).badge, "Posted to EBS" + ebsStatus(invoice).text);
        }
        if (!invoice.locked_by && !isSent(invoice)) {
            cell.appendChild(App.el("span", "text-muted", "Not sent"));
        }
        return cell;
    }

    function addListBadge(cell, colour, label) {
        var badge = App.createStatusBadge(colour, label);
        badge.classList.add("matching-badge");
        cell.appendChild(badge);
    }

    function openArrowCell() {
        var cell = App.el("td");
        var actions = App.el("div", "doc-row__actions");
        actions.appendChild(App.icon("chevron-right", "doc-row__chevron"));
        cell.appendChild(actions);
        return cell;
    }

    /* ---------------- 8. Invoice page ---------------- */

    async function showInvoice() {
        try {
            currentInvoice = await loadInvoice(invoiceId);
        } catch (error) {
            if (error.status === 404) {
                byId("matching-missing").hidden = false;
                return;
            }
            if (error.code === "INVOICE_LOCKED") {
                byId("matching-locked-text").textContent = error.message;
                byId("matching-locked").hidden = false;
                return;
            }
            throw error;
        }
        keepLock();
        byId("matching-invoice").hidden = false;
        renderInvoice();
        if (currentInvoice.autoFilled.length > 0) {
            App.toast({ type: "info", title: "Filled from the scan: " + currentInvoice.autoFilled.join(", "),
                message: "Check them, then press Save Validation." });
        }
        connectButtons();
        connectLov();
    }

    function redrawInvoice() {
        window.setTimeout(function () {
            var label = document.activeElement.getAttribute("aria-label");
            renderInvoice();
            var boxes = byId("matching-invoice").querySelectorAll("input, select, .lov-field");
            for (var i = 0; i < boxes.length; i++) {
                if (label && boxes[i].getAttribute("aria-label") === label) {
                    boxes[i].focus();
                }
            }
        }, 0);
    }

    function renderInvoice() {
        byId("invoice-title").textContent = "Invoice " + (currentInvoice.sc_invoice_no || "-");
        showInvoiceMeta();
        renderHeader();
        renderLines();
        renderTotals();
        showSentState();
    }

    function showInvoiceMeta() {
        var meta = byId("invoice-meta");
        meta.textContent = (currentInvoice.sc_vendor_name || "-") + " · ID " + currentInvoice.sc_id;
        if (!isSent(currentInvoice)) {
            return;
        }
        meta.textContent += " · Posted to EBS, request " + (currentInvoice.ebs_request_id || "-");
        var status = ebsStatus(currentInvoice);
        if (status.label) {
            var badge = App.createStatusBadge(status.badge, status.label);
            badge.classList.add("matching-badge");
            meta.appendChild(badge);
        }
    }

    function renderHeader() {
        var body = byId("header-rows");
        body.textContent = "";
        currentInvoice.header.forEach(function (row) {
            var tr = App.el("tr");
            var label = App.el("th", "check-table__label", row.label);
            label.scope = "row";
            tr.appendChild(label);
            tr.appendChild(App.el("td", null, row.scan));
            var ebsCell = row.lovColumns ? lovCell(row) : typedCell(row, tr);
            colourEbsField(ebsCell, headerState(row));
            tr.appendChild(ebsCell);
            tr.appendChild(checkCell(row));
            body.appendChild(tr);
        });
    }

    function lovCell(row) {
        var cell = App.el("td");
        var field = App.el("button", "form-input check-table__input lov-field");
        field.type = "button";
        field.disabled = Boolean(row.loading) || isReadOnly(currentInvoice);
        field.title = row.ebs || "Select";
        field.setAttribute("aria-label", "Oracle EBS " + row.label);
        field.setAttribute("aria-haspopup", "dialog");

        var valueClass = row.ebs ? "lov-field__value" : "lov-field__value lov-field__value--empty";
        field.appendChild(App.el("span", valueClass, row.ebs || "Select"));
        field.appendChild(App.icon("search", "icon--sm"));

        field.addEventListener("click", function () {
            openLov(row, "");
        });
        // Ctrl+C on a list field copies its value (the text of a button cannot be selected with the mouse)
        field.addEventListener("copy", function (event) {
            if (row.ebs) {
                event.clipboardData.setData("text/plain", row.ebs);
                event.preventDefault();
            }
        });
        field.addEventListener("keydown", function (event) {
            if (event.key.length === 1 && event.key !== " " && !event.ctrlKey && !event.altKey && !event.metaKey) {
                event.preventDefault();
                openLov(row, event.key);
            }
        });
        cell.appendChild(field);
        return cell;
    }

    var MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

    // '19-JUN-2026' -> '2026-06-19' (the calendar box wants this form). Wrong or empty -> ''
    function toCalendarDate(text) {
        var parts = String(text || "").trim().toUpperCase().split("-");
        var month = MONTHS.indexOf(parts[1]) + 1;
        if (parts.length !== 3 || month === 0) {
            return "";
        }
        return parts[2] + "-" + (month < 10 ? "0" : "") + month + "-" + parts[0];
    }

    // '2026-06-19' -> '19-JUN-2026' (the form we save and compare). Empty -> ''
    function fromCalendarDate(text) {
        var parts = String(text || "").split("-");
        if (parts.length !== 3) {
            return "";
        }
        return parts[2] + "-" + MONTHS[Number(parts[1]) - 1] + "-" + parts[0];
    }

    // A field that is not from a list: the user can type it by hand
    function typedCell(row, tr) {
        var cell = App.el("td");
        var input = App.el("input", "form-input check-table__input check-table__shown");
        var isDate = row.key === "invoice_date";
        input.type = isDate ? "date" : "text";
        input.value = isDate ? toCalendarDate(row.ebs) : row.ebs;
        // The Invoice Number box stays open on a duplicate, so the user can change the number
        input.disabled = row.key === "invoice" ? isSent(currentInvoice) : isReadOnly(currentInvoice);
        input.setAttribute("aria-label", "Oracle EBS " + row.label);
        if (row.key === "invoice") {
            // Ask EBS once the user leaves the box, not on every key
            input.addEventListener("change", function () {
                recheckPosted(currentInvoice);
            });
        }
        input.addEventListener("input", function () {
            row.ebs = isDate ? fromCalendarDate(input.value) : input.value.trim();
            input.classList.remove("ebs-match", "ebs-mismatch");
            var state = headerState(row);
            if (state) {
                input.classList.add("ebs-" + state);
            }
            tr.replaceChild(checkCell(row), tr.lastChild);
        });
        cell.appendChild(input);
        return cell;
    }

    function colourEbsField(cell, state) {
        if (state) {
            cell.querySelector(".lov-field, .check-table__shown").classList.add("ebs-" + state);
        }
    }

    function checkCell(row) {
        var cell = App.el("td", "check-table__check");
        var result = checkRow(currentInvoice, row);
        if (!result) {
            return cell;
        }
        if (result.state === "ok") {
            cell.appendChild(resultBadge("ok", "Verified"));
        } else {
            cell.appendChild(resultBadge("stop", result.badge || "Review"));
            cell.appendChild(App.el("small", "check-table__reason", result.reason));
        }
        return cell;
    }

    function renderLines() {
        var headRow = byId("line-head");
        var body = byId("line-rows");
        headRow.textContent = "";
        body.textContent = "";

        LINE_COLUMNS.forEach(function (column) {
            var th = App.el("th", column.number ? "check-table__num" : null, column.label);
            if (column.red) {
                th.classList.add("check-table__head--red");
            }
            th.scope = "col";
            headRow.appendChild(th);
        });

        currentInvoice.lines.forEach(function (line) {
            body.appendChild(lineRow(line));
        });
    }

    function lineRow(line) {
        var tr = App.el("tr");
        LINE_COLUMNS.forEach(function (column) {
            tr.appendChild(lineCell(line, column));
        });
        return tr;
    }

    function lineCell(line, column) {
        if (column.lov === "po") {
            return poCell(line);
        }
        if (column.lov === "po_line") {
            return poLineCell(line);
        }
        if (column.lov === "grn") {
            return grnCell(line);
        }
        if (column.edit) {
            return numberCell(line, column);
        }
        return App.el("td", column.number ? "check-table__num" : null, showValue(column, line[column.key]));
    }

    function poCell(line) {
        var po = "PO " + line.poRow.ebs;
        var scanned = scannedPoNumber(currentInvoice, line) || "none";
        return colouredLovCell(line.poRow, poState(currentInvoice, line), {
            match: po + " is the scanned PO and a PO of the chosen supplier and site",
            mismatch: po + " is not a PO of the chosen supplier and site. Choose one from the list.",
            chosen: po + " was chosen by hand. The scanned PO is '" + scanned + "'."
        });
    }

    function grnState(line) {
        var scanned = String(line.sc_grn_number || "").trim();
        if (line.grnRow.ebs === "" || scanned === "") {
            return "";
        }
        return line.grnRow.ebs === scanned ? "match" : "mismatch";
    }

    function grnCell(line) {
        var grn = "GRN " + line.grnRow.ebs;
        return colouredLovCell(line.grnRow, grnState(line), {
            match: grn + " is the scanned GRN",
            mismatch: grn + " is not the scanned GRN '" + line.sc_grn_number + "'. Check it, or choose another from the list."
        });
    }

    function poLineCell(line) {
        var item = line.ebs_item_description;
        return colouredLovCell(line.poLineRow, itemState(line), {
            match: item + " has every word of the scanned description",
            mismatch: item + " does not have every word of the scanned description '" + line.sc_desc +
                "'. Check it, or choose another PO line from the list."
        });
    }

    function numberCell(line, column) {
        var cell = App.el("td");
        var input = App.el("input", "form-input check-table__input check-table__num ebs-edit");
        input.type = "text";
        input.inputMode = "decimal";
        input.value = textOf(line[column.key]);
        input.setAttribute("aria-label", "Oracle EBS " + column.label + ", line " + line.sc_line_no);
        input.dataset.key = column.key;
        input.disabled = isReadOnly(currentInvoice);
        colourNumberBox(input, line, column);
        input.addEventListener("input", function () {
            numberTyped(input, line, column);
        });
        cell.appendChild(input);
        return cell;
    }

    function numberTyped(input, line, column) {
        line[column.key] = input.value;
        colourNumberBox(input, line, column);
        if (FORMULA_INPUTS.indexOf(column.key) !== -1) {
            lineFormulas(line);
            showFormulaResults(input.closest("tr"), line);
        }
        renderTotals();
    }

    function showFormulaResults(tr, line) {
        FORMULA_OUTPUTS.forEach(function (key) {
            var input = tr.querySelector('input[data-key="' + key + '"]');
            if (input) {
                input.value = textOf(line[key]);
                colourNumberBox(input, line, findLineColumn(key));
            }
        });
    }

    function lineIsMatched(line) {
        if (!IS_PO_MATCHING) {
            return true;
        }
        return Boolean(line.ebs_po_header_id && line.ebs_po_line_id && line.ebs_rcv_transaction_id);
    }

    function numberProblem(line, column) {
        var scan = textOf(line[column.scanKey]).trim();
        var ebs = textOf(line[column.key]).trim();
        if (scan === "" || ebs === "") {
            return "";
        }
        var scanNumber = toNumber(scan);
        var ebsNumber = toNumber(ebs);
        if (scanNumber === null || ebsNumber === null || Math.abs(scanNumber - ebsNumber) >= 0.005) {
            return "Scan: " + scan;
        }
        if (!lineIsMatched(line)) {
            return "";
        }
        if (!IS_PO_MATCHING) {
            return "";
        }
        if (column.key === "ebs_inv_quantity" && ebsNumber > Number(line.ebs_grn_quantity)) {
            return "More than the GRN quantity " + line.ebs_grn_quantity;
        }
        if (column.key === "ebs_po_unit_price" && Math.abs(ebsNumber - Number(line.ebs_po_line_price)) >= 0.005) {
            return "The PO line price is " + line.ebs_po_line_price;
        }
        return "";
    }

    function numberState(line, column) {
        if (numberProblem(line, column) !== "") {
            return "mismatch";
        }
        var scan = textOf(line[column.scanKey]).trim();
        var ebs = textOf(line[column.key]).trim();
        if (scan === "" || ebs === "" || !lineIsMatched(line)) {
            return "";
        }
        return "match";
    }

    function colourNumberBox(input, line, column) {
        var state = numberState(line, column);
        input.classList.remove("ebs-match", "ebs-mismatch");
        input.title = "";
        if (state === "match") {
            input.classList.add("ebs-match");
            input.title = "Same as the scan and correct for the PO line and GRN";
        } else if (state === "mismatch") {
            input.classList.add("ebs-mismatch");
            input.title = numberProblem(line, column);
        }
    }

    function colouredLovCell(row, state, titles) {
        var cell = lovCell(row);
        colourEbsField(cell, state);
        if (state) {
            cell.querySelector(".lov-field").title = titles[state];
        }
        return cell;
    }

    function renderTotals() {
        var box = byId("totals");
        var result = checkTotals(currentInvoice);
        box.textContent = "";
        [["Lines", result.lines], ["Sales tax", result.tax], ["Discount", currentInvoice.sc_discount_amount],
            ["Further tax", currentInvoice.sc_further_tax], ["Total", result.total]].forEach(function (pair) {
            var item = App.el("div", "matching-totals__item");
            item.appendChild(App.el("span", "text-muted", pair[0]));
            item.appendChild(App.el("strong", null, money(pair[1])));
            box.appendChild(item);
        });
        var last = App.el("div", "matching-totals__item");
        last.appendChild(resultBadge(result.state));
        last.appendChild(App.el("small", "check-table__reason", result.reason));
        box.appendChild(last);
    }

    /* ---------------- 9. LOV popup ---------------- */

    var LOV_MAX_ROWS = 200;
    var lovRow = null;
    var lovShown = [];
    var lovActive = 0;

    function matchesFind(text, find) {
        var lower = String(text || "").toLowerCase();
        var parts = find.toLowerCase().split("%");
        var from = 0;
        for (var i = 0; i < parts.length; i++) {
            var at = lower.indexOf(parts[i], from);
            if (at === -1) {
                return false;
            }
            from = at + parts[i].length;
        }
        return true;
    }

    function lovItemMatches(item, find) {
        for (var i = 0; i < lovRow.lovColumns.length; i++) {
            if (matchesFind(item[lovRow.lovColumns[i].key], find)) {
                return true;
            }
        }
        return false;
    }

    function lovValue(item) {
        var key = lovRow.valueKey || lovRow.lovColumns[0].key;
        return item[key];
    }

    function isChosenLovItem(item) {
        if (lovRow.key === "po") {
            return item.po_header_id === lovRow.line.ebs_po_header_id;
        }
        if (lovRow.key === "po_line") {
            return item.po_line_id === lovRow.line.ebs_po_line_id;
        }
        if (lovRow.key === "grn") {
            return item.rcv_transaction_id === lovRow.line.ebs_rcv_transaction_id;
        }
        return lovValue(item) === lovRow.ebs;
    }

    function openLov(row, findText) {
        lovRow = row;
        byId("lov-title").textContent = row.label;
        showLovHint(row);
        drawLovHead();
        byId("lov-find").value = findText;
        filterLov();
        highlightChosenItem();
        drawLovRows();
        var dialog = byId("lov-dialog");
        centreDialog(dialog);
        dialog.showModal();
        byId("lov-find").focus();
    }

    // A list of one invoice line shows the scanned quantity of that line, so the user can pick the right one
    function showLovHint(row) {
        var hint = byId("lov-hint");
        hint.hidden = !row.line;
        if (row.line) {
            hint.textContent = "Scan Qty: " + textOf(row.line.sc_quantity);
        }
    }

    function drawLovHead() {
        var head = byId("lov-head");
        head.textContent = "";
        lovRow.lovColumns.forEach(function (column) {
            var th = App.el("th", column.number ? "doc-table__num" : null, column.label);
            th.scope = "col";
            head.appendChild(th);
        });
    }

    function highlightChosenItem() {
        for (var i = 0; i < lovShown.length; i++) {
            if (isChosenLovItem(lovShown[i])) {
                lovActive = i;
            }
        }
    }

    function centreDialog(dialog) {
        dialog.style.margin = "";
        dialog.style.left = "";
        dialog.style.top = "";
        dialog.style.right = "";
        dialog.style.bottom = "";
    }

    function filterLov() {
        var find = byId("lov-find").value.trim();
        var found = 0;
        lovShown = [];
        lovRow.lov.forEach(function (item) {
            if (find === "" || lovItemMatches(item, find)) {
                found++;
                if (lovShown.length < LOV_MAX_ROWS) {
                    lovShown.push(item);
                }
            }
        });
        lovActive = 0;

        var count = found + (found === 1 ? " row" : " rows");
        if (found > LOV_MAX_ROWS) {
            count = "First " + LOV_MAX_ROWS + " of " + found + " rows. Type in Find to see fewer.";
        }
        byId("lov-count").textContent = count;
        byId("lov-empty").hidden = found > 0;
    }

    function drawLovRows() {
        var body = byId("lov-rows");
        body.textContent = "";
        lovShown.forEach(function (item, index) {
            var tr = App.el("tr", "lov__row");
            lovRow.lovColumns.forEach(function (column) {
                tr.appendChild(App.el("td", column.number ? "doc-table__num" : null, showValue(column, item[column.key])));
            });
            tr.addEventListener("click", function () {
                highlightLov(index);
                byId("lov-find").focus();
            });
            tr.addEventListener("dblclick", function () {
                chooseLov(item);
            });
            body.appendChild(tr);
        });
        highlightLov(lovActive);
    }

    function highlightLov(index) {
        var rows = byId("lov-rows").children;
        lovActive = index;
        for (var i = 0; i < rows.length; i++) {
            rows[i].classList.toggle("is-active", i === index);
            rows[i].setAttribute("aria-selected", i === index ? "true" : "false");
        }
        if (rows[index]) {
            rows[index].scrollIntoView({ block: "nearest" });
        }
    }

    function moveLov(step) {
        var next = lovActive + step;
        if (next >= 0 && next < lovShown.length) {
            highlightLov(next);
        }
    }

    function chooseActiveLov() {
        if (lovShown.length) {
            chooseLov(lovShown[lovActive]);
        }
    }

    function chooseLov(item) {
        var row = lovRow;
        row.ebs = item ? lovValue(item) : "";
        fillFromChoice(row, item);
        byId("lov-dialog").close();
        redrawInvoice();
        loadNextLovs(row, item);
    }

    function fillFromChoice(row, item) {
        if (row.key === "supplier") {
            fillFromSupplier(currentInvoice, item);
        } else if (row.key === "site") {
            showSiteAddress(currentInvoice);
        } else if (row.key === "po") {
            fillFromPo(row.line, item);
        } else if (row.key === "po_line") {
            fillFromPoLine(row.line, item);
        } else if (row.key === "grn") {
            fillFromGrn(row.line, item);
        }
    }

    function loadNextLovs(row, item) {
        if (row.key === "supplier") {
            recheckPosted(currentInvoice);
            reloadSites(currentInvoice);
            reloadPos(currentInvoice);
        } else if (row.key === "site") {
            reloadPos(currentInvoice);
        } else if (row.key === "po" && item) {
            reloadPoLines(currentInvoice, row.line, item.po_header_id);
        } else if (row.key === "po_line" && item) {
            reloadGrns(currentInvoice, row.line, row.line.ebs_po_header_id, item.po_line_id);
        }
    }

    function connectLov() {
        var dialog = byId("lov-dialog");
        var find = byId("lov-find");

        find.addEventListener("input", function () {
            filterLov();
            drawLovRows();
        });
        find.addEventListener("keydown", function (event) {
            if (event.key === "ArrowDown") {
                event.preventDefault();
                moveLov(1);
            } else if (event.key === "ArrowUp") {
                event.preventDefault();
                moveLov(-1);
            } else if (event.key === "Enter") {
                event.preventDefault();
                chooseActiveLov();
            }
        });

        byId("lov-ok").addEventListener("click", chooseActiveLov);
        byId("lov-clear").addEventListener("click", function () {
            chooseLov(null);
        });
        byId("lov-cancel").addEventListener("click", function () {
            dialog.close();
        });
        byId("lov-close").addEventListener("click", function () {
            dialog.close();
        });
        var pressedOutside = false;
        dialog.addEventListener("pointerdown", function (event) {
            pressedOutside = isOutside(dialog, event);
        });
        dialog.addEventListener("click", function (event) {
            if (event.target === dialog && pressedOutside && isOutside(dialog, event)) {
                dialog.close();
            }
        });

        connectLovMove(dialog);
    }

    function isOutside(dialog, event) {
        var box = dialog.getBoundingClientRect();
        return event.clientX < box.left || event.clientX > box.right ||
            event.clientY < box.top || event.clientY > box.bottom;
    }

    function connectLovMove(dialog) {
        var head = dialog.querySelector(".lov__head");
        var moving = false;
        var startX = 0;
        var startY = 0;
        var startLeft = 0;
        var startTop = 0;

        head.addEventListener("pointerdown", function (event) {
            if (event.button !== 0 || event.target.closest("button")) {
                return;
            }
            var box = dialog.getBoundingClientRect();
            dialog.style.margin = "0";
            dialog.style.right = "auto";
            dialog.style.bottom = "auto";
            dialog.style.left = box.left + "px";
            dialog.style.top = box.top + "px";
            startX = event.clientX;
            startY = event.clientY;
            startLeft = box.left;
            startTop = box.top;
            moving = true;
            head.setPointerCapture(event.pointerId);
            event.preventDefault();
        });

        head.addEventListener("pointermove", function (event) {
            if (!moving) {
                return;
            }
            var box = dialog.getBoundingClientRect();
            var left = startLeft + event.clientX - startX;
            var top = startTop + event.clientY - startY;
            left = Math.max(0, Math.min(left, window.innerWidth - box.width));
            top = Math.max(0, Math.min(top, window.innerHeight - box.height));
            dialog.style.left = left + "px";
            dialog.style.top = top + "px";
        });

        head.addEventListener("pointerup", function () {
            moving = false;
        });
        head.addEventListener("pointercancel", function () {
            moving = false;
        });
    }

    /* ---------------- 9b. Lock ---------------- */

    var LOCK_EVERY_MS = 30 * 1000;

    function keepLock() {
        var lockTimer = window.setInterval(function () {
            App.apiRequest("/api/validation/" + currentInvoice.sc_id + "/lock", { method: "POST" })
                .catch(function (error) {
                    if (error.code === "INVOICE_LOCKED") {
                        window.clearInterval(lockTimer);
                        byId("save-button").disabled = true;
                        byId("transfer-button").disabled = true;
                    }
                    showError(error);
                });
        }, LOCK_EVERY_MS);

        window.addEventListener("pagehide", function () {
            navigator.sendBeacon(App.url("/api/validation/" + currentInvoice.sc_id + "/unlock"));
        });
    }

    /* ---------------- 10. Save ---------------- */

    function connectButtons() {
        byId("save-button").addEventListener("click", function () {
            saveInvoice().catch(showError);
        });
        byId("transfer-button").addEventListener("click", function () {
            transferInvoice().catch(showError);
        });
        byId("post-close").addEventListener("click", closePostPopup);
        document.addEventListener("keydown", function (event) {
            // Esc closes the popup only after posting has finished
            if (event.key === "Escape" && !byId("post-close").hidden) {
                closePostPopup();
            }
        });
    }

    async function saveInvoice() {
        var button = byId("save-button");
        button.disabled = true;
        try {
            await sendMatching();
            await reloadInvoice();
            App.toast({ type: "success", title: "Validation saved" });
        } finally {
            showSentState();
        }
    }

    async function reloadInvoice() {
        currentInvoice = await loadInvoice(currentInvoice.sc_id);
        App.clearMessage(byId("matching-message"));
        renderInvoice();
    }

    async function sendMatching() {
        var row = findRow(currentInvoice, "batch_name");
        var supplierRow = findRow(currentInvoice, "supplier");
        var siteRow = findRow(currentInvoice, "site");
        var currencyRow = findRow(currentInvoice, "currency");
        await App.apiRequest("/api/validation/" + currentInvoice.sc_id, {
            method: "PUT",
            headers: { Accept: "application/json", "Content-Type": "application/json" },
            body: JSON.stringify({ batch_name: row.ebs, vendor_name: supplierRow.ebs,
                vendor_site_code: siteRow.ebs, currency_code: currencyRow.ebs, lines: chosenPoLines(),
                ntn: findRow(currentInvoice, "ntn").ebs, strn: findRow(currentInvoice, "strn").ebs,
                invoice_num: findRow(currentInvoice, "invoice").ebs,
                invoice_date: findRow(currentInvoice, "invoice_date").ebs,
                fbr_invoice_no: findRow(currentInvoice, "fbr_invoice").ebs })
        });
    }

    function chosenPoLines() {
        var lines = [];
        currentInvoice.lines.forEach(function (line) {
            var saved = { sc_line_no: line.sc_line_no, po_header_id: line.ebs_po_header_id || null,
                po_line_id: line.ebs_po_line_id || null, rcv_transaction_id: line.ebs_rcv_transaction_id || null };
            LINE_COLUMNS.forEach(function (column) {
                if (column.edit) {
                    saved[column.key.replace("ebs_", "")] = line[column.key];
                }
            });
            lines.push(saved);
        });
        return lines;
    }

    /* ---------------- 11. Transfer to EBS ---------------- */

    /* ---- 11a. Send ---- */

    async function transferInvoice() {
        var button = byId("transfer-button");
        byId("save-button").disabled = true;
        button.disabled = true;
        button.classList.add("is-sending");
        byId("transfer-text").textContent = "Posting...";
        openPostPopup();
        try {
            await runPostStep("save", 30, sendMatching);
            await runPostStep("send", 65, function () {
                return App.apiRequest("/api/validation/" + currentInvoice.sc_id + "/transfer", { method: "POST" });
            });
            await runPostStep("status", 90, reloadInvoice);
            finishPostPopup();
            playSentAnimation();
            App.toast({ type: "success", title: "Posted to EBS",
                message: requestText(currentInvoice) + ebsStatus(currentInvoice).text + "." });
        } catch (error) {
            failPostPopup(error.message);
            throw error;
        } finally {
            button.classList.remove("is-sending");
            showSentState();
        }
    }

    // Green ring + check pop for a moment after a successful post
    function playSentAnimation() {
        var button = byId("transfer-button");
        button.classList.add("is-done");
        window.setTimeout(function () {
            button.classList.remove("is-done");
        }, 1200);
    }

    /* ---- 11a. Send: popup with steps (like the Import page) ---- */

    var POST_STEPS = ["save", "send", "status", "done"];
    var currentPostStep = null;

    function postDialog() {
        return byId("post-overlay").querySelector(".post-dialog");
    }

    function openPostPopup() {
        postDialog().classList.remove("is-success", "is-failed");
        byId("post-title").textContent = "Posting to Oracle EBS";
        byId("post-subtitle").textContent = byId("invoice-title").textContent + " · Please keep this page open";
        byId("post-progress-bar").style.width = "5%";
        byId("post-close").hidden = true;
        for (var i = 0; i < POST_STEPS.length; i++) {
            setPostStep(POST_STEPS[i], null);
        }
        currentPostStep = null;
        byId("post-overlay").hidden = false;
    }

    // One step: spinner while it works, then a check and the bar moves on
    async function runPostStep(name, percent, work) {
        currentPostStep = name;
        setPostStep(name, "active");
        await work();
        setPostStep(name, "done");
        byId("post-progress-bar").style.width = percent + "%";
        // short pause so the user can see each step finish
        await wait(350);
    }

    function finishPostPopup() {
        currentPostStep = null;
        setPostStep("done", "done", requestText(currentInvoice) + ebsStatus(currentInvoice).text + ".");
        byId("post-progress-bar").style.width = "100%";
        postDialog().classList.add("is-success");
        byId("post-title").textContent = "Posted to Oracle EBS";
        byId("post-subtitle").textContent = byId("invoice-title").textContent + " is posted";
        showPostClose("Done");
        window.setTimeout(closePostPopup, 3000);
    }

    function failPostPopup(message) {
        if (currentPostStep) {
            setPostStep(currentPostStep, "failed", message);
        }
        postDialog().classList.add("is-failed");
        byId("post-title").textContent = "Could not post to EBS";
        byId("post-subtitle").textContent = "See the red step below for the reason.";
        showPostClose("Close");
    }

    function showPostClose(text) {
        byId("post-close").textContent = text;
        byId("post-close").hidden = false;
        byId("post-close").focus();
    }

    function closePostPopup() {
        byId("post-overlay").hidden = true;
    }

    // Same look as setStep on the Import page: spinner, check, x or the step's own icon
    function setPostStep(name, stepState, text) {
        var step = byId("post-overlay").querySelector('[data-post-step="' + name + '"]');
        var marker = step.querySelector(".timeline__marker");
        step.classList.remove("is-active", "is-done", "is-failed");
        marker.textContent = "";
        if (stepState === "active") {
            step.classList.add("is-active");
            marker.appendChild(App.el("span", "spinner"));
        } else if (stepState === "done") {
            step.classList.add("is-done");
            marker.appendChild(App.icon("check"));
        } else if (stepState === "failed") {
            step.classList.add("is-failed");
            marker.appendChild(App.icon("x"));
        } else {
            marker.appendChild(App.icon(marker.getAttribute("data-icon")));
        }
        var textElement = step.querySelector("[data-step-text]");
        if (!textElement.hasAttribute("data-original")) {
            textElement.setAttribute("data-original", textElement.textContent);
        }
        textElement.textContent = text || textElement.getAttribute("data-original");
    }

    function wait(milliseconds) {
        return new Promise(function (resolve) {
            window.setTimeout(resolve, milliseconds);
        });
    }

    /* ---- 11b. Read only ---- */

    function isSent(invoice) {
        return invoice.ebs_transfer_flag === "Y";
    }

    // Read only: posted to EBS, or the same invoice number is already in EBS for this supplier
    function isReadOnly(invoice) {
        return isSent(invoice) || Boolean(invoice.postedInvoiceId);
    }

    function showSentState() {
        var sent = isSent(currentInvoice);
        var locked = isReadOnly(currentInvoice);
        byId("save-button").disabled = locked;
        byId("transfer-button").disabled = locked;
        byId("transfer-text").textContent = sent ? "Posted to EBS" : "Post to EBS";
        byId("transfer-button").classList.toggle("is-sent", sent);
        if (sent) {
            byId("transfer-button").title = requestText(currentInvoice);
        } else if (locked) {
            byId("transfer-button").title = "Duplicate invoice: already posted, INVOICE_ID " + currentInvoice.postedInvoiceId;
        } else {
            byId("transfer-button").title = "";
        }
    }

    function requestText(invoice) {
        return "Payables import request " + (invoice.ebs_request_id || "-");
    }

    /* ---- 11c. Status ---- */

    var EBS_STATUSES = {
        SUCCESS: { badge: "saved", label: "Success" },
        PROCESSING: { badge: "needs_review", label: "Processing" },
        REJECTED: { badge: "failed", label: "Rejected" },
        FAILED: { badge: "failed", label: "Failed" }
    };

    function ebsStatus(invoice) {
        var status = EBS_STATUSES[invoice.ebs_status];
        if (!status) {
            return { badge: "saved", label: "", text: "" };
        }
        return { badge: status.badge, label: status.label, text: " · " + status.label };
    }

    /* ---------------- Start ---------------- */

    if (invoiceId) {
        showInvoice().catch(showError);
    } else {
        showList().catch(showError);
    }
})();
