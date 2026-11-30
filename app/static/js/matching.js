(function () {
    "use strict";

    /* ---------------- Page state and small helpers ---------------- */

    var root = document.getElementById("matching-root");
    var invoiceId = root.getAttribute("data-invoice-id");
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
            return "-";
        }
        return field.money ? money(value) : String(value);
    }

    function digitsOnly(text) {
        return String(text || "").replace(/[^0-9]/g, "");
    }

    function plainName(text) {
        return String(text || "").trim().replace(/\s+/g, " ").toLowerCase();
    }

    function findRow(invoice, key) {
        for (var i = 0; i < invoice.header.length; i++) {
            if (invoice.header[i].key === key) {
                return invoice.header[i];
            }
        }
        return null;
    }

    function findLineColumn(key) {
        for (var i = 0; i < LINE_COLUMNS.length; i++) {
            if (LINE_COLUMNS[i].key === key) {
                return LINE_COLUMNS[i];
            }
        }
        return null;
    }

    function toNumber(value) {
        var text = String(value === null || value === undefined ? "" : value).replace(/,/g, "").trim();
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
        { key: "grn_uom", label: "UOM" }
    ];

    var HEADER_ROWS = [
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
        { key: "po", label: "PO Number", scanKey: "sc_po_number", ebsKey: "ebs_po_number", compare: "text" },
        { key: "gate_pass", label: "Gate Pass Number", scanKey: "sc_gate_pass_no" },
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

    var LINE_COLUMNS = [
        { key: "sc_line_no", label: "#" },
        { key: "sc_po_number", label: "PO Number" },
        { key: "ebs_po_number", label: "EBS PO Number", lov: "po" },
        { key: "ebs_po_line_number", label: "EBS PO Line Number", lov: "po_line" },
        { key: "ebs_grn_number", label: "EBS GRN Number", lov: "grn" },
        { key: "sc_desc", label: "Description" },
        { key: "ebs_item_description", label: "EBS Item Description" },
        { key: "ebs_item_code", label: "EBS Item Code" },
        { key: "sc_uom", label: "UOM" },
        { key: "ebs_po_uom", label: "EBS PO UOM" },
        { key: "ebs_po_quantity", label: "EBS PO Line Qty", number: true },
        { key: "ebs_grn_quantity", label: "EBS GRN Qty", number: true },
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
        var invoices = await App.apiRequest("/api/matching");
        return invoices.map(prepareInvoice);
    }

    async function loadInvoice(id) {
        var invoice = prepareInvoice(await App.apiRequest("/api/matching/" + id));
        var lists = await Promise.all([
            App.apiRequest("/api/matching/batches"),
            App.apiRequest("/api/matching/suppliers"),
            App.apiRequest("/api/matching/currencies")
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

        invoice.poLinesOfPo = {};
        invoice.grnsOfPoLine = {};
        await loadPos(invoice);
        await prepareLines(invoice);
        return invoice;
    }

    /* ---------------- 3. Header ---------------- */

    async function loadSites(invoice) {
        var supplierRow = findRow(invoice, "supplier");
        var siteRow = findRow(invoice, "site");
        siteRow.lov = [];
        for (var i = 0; i < supplierRow.lov.length; i++) {
            var supplier = supplierRow.lov[i];
            if (supplier.vendor_name === supplierRow.ebs) {
                var sites = await App.apiRequest("/api/matching/suppliers/" + supplier.vendor_id + "/sites");
                if (supplierRow.ebs === supplier.vendor_name) {
                    siteRow.lov = sites;
                    showSiteAddress(invoice);
                }
                return;
            }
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
        var addressRow = findRow(invoice, "address");
        addressRow.ebs = "";
        for (var i = 0; i < siteRow.lov.length; i++) {
            if (siteRow.lov[i].vendor_site_code === siteRow.ebs) {
                addressRow.ebs = siteRow.lov[i].address_line1 || "";
            }
        }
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
        for (var i = 0; i < currencyRow.lov.length; i++) {
            if (currencyRow.lov[i].currency_code === scanned) {
                currencyRow.ebs = scanned;
                return true;
            }
        }
        return false;
    }

    /* ---------------- 5. Lines ---------------- */

    function chosenSupplierAndSite(invoice) {
        var supplierRow = findRow(invoice, "supplier");
        var siteRow = findRow(invoice, "site");
        var vendorId = null;
        var vendorSiteId = null;
        supplierRow.lov.forEach(function (supplier) {
            if (supplier.vendor_name === supplierRow.ebs) {
                vendorId = supplier.vendor_id;
            }
        });
        siteRow.lov.forEach(function (site) {
            if (site.vendor_site_code === siteRow.ebs) {
                vendorSiteId = site.vendor_site_id;
            }
        });
        if (vendorId === null || vendorSiteId === null) {
            return null;
        }
        return { vendorId: vendorId, vendorSiteId: vendorSiteId };
    }

    async function loadPos(invoice) {
        invoice.pos = [];
        var ids = chosenSupplierAndSite(invoice);
        if (ids) {
            invoice.pos = await App.apiRequest("/api/matching/pos?vendor_id=" + ids.vendorId +
                "&vendor_site_id=" + ids.vendorSiteId);
        }
    }

    async function loadPoLines(invoice, poHeaderId) {
        if (!invoice.poLinesOfPo[poHeaderId]) {
            invoice.poLinesOfPo[poHeaderId] = await App.apiRequest("/api/matching/pos/" + poHeaderId + "/lines");
        }
        return invoice.poLinesOfPo[poHeaderId];
    }

    async function loadGrns(invoice, poHeaderId, poLineId) {
        if (!invoice.grnsOfPoLine[poLineId]) {
            invoice.grnsOfPoLine[poLineId] = await App.apiRequest("/api/matching/pos/" + poHeaderId +
                "/lines/" + poLineId + "/grns");
        }
        return invoice.grnsOfPoLine[poLineId];
    }

    async function prepareLines(invoice) {
        for (var i = 0; i < invoice.lines.length; i++) {
            var line = invoice.lines[i];
            line.poRow = { key: "po", label: "EBS PO Number, line " + line.sc_line_no,
                ebs: String(line.ebs_po_number || ""), lov: invoice.pos, lovColumns: PO_LOV_COLUMNS, line: line };
            line.poLineRow = { key: "po_line", label: "EBS PO Line Number, line " + line.sc_line_no,
                ebs: "", lov: [], lovColumns: PO_LINE_LOV_COLUMNS, valueKey: "po_line_number", line: line };
            line.grnRow = { key: "grn", label: "EBS GRN Number, line " + line.sc_line_no,
                ebs: String(line.ebs_grn_number || ""), lov: [], lovColumns: GRN_LOV_COLUMNS, line: line };
            if (line.ebs_po_header_id && line.ebs_po_line_id) {
                line.grnRow.lov = await loadGrns(invoice, line.ebs_po_header_id, line.ebs_po_line_id);
                matchGrn(line);
            }
            line.ebs_item_code = "";
            line.ebs_item_description = "";
            line.ebs_po_quantity = null;
            if (line.ebs_po_header_id) {
                line.poLineRow.lov = await loadPoLines(invoice, line.ebs_po_header_id);
                line.poLineRow.lov.forEach(function (poLine) {
                    if (poLine.po_line_id === line.ebs_po_line_id) {
                        line.ebs_item_code = poLine.item_code || "";
                        line.ebs_po_quantity = poLine.po_quantity;
                        line.ebs_item_description = poLine.item_description || "";
                        line.poLineRow.ebs = String(poLine.po_line_number);
                    }
                });
            }
            await fillPoFromScan(invoice, line);
            await matchPoLine(invoice, line);
        }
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

    async function matchPoLine(invoice, line) {
        var scanWords = wordsOf(line.sc_desc);
        if (!line.ebs_po_header_id || line.ebs_po_line_id || scanWords.length === 0) {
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
        var quantity = Number(line.sc_quantity);
        if (!line.ebs_po_line_id || line.ebs_rcv_transaction_id || !quantity) {
            return;
        }
        var found = [];
        line.grnRow.lov.forEach(function (grn) {
            if (Number(grn.grn_quantity) === quantity) {
                found.push(grn);
            }
        });
        if (found.length === 1) {
            fillFromGrn(line, found[0]);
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
        line.ebs_item_code = poLine ? (poLine.item_code || "") : "";
        line.ebs_po_quantity = poLine ? poLine.po_quantity : null;
        line.ebs_item_description = poLine ? (poLine.item_description || "") : "";
        line.poLineRow.ebs = poLine ? String(poLine.po_line_number) : "";
        fillFromGrn(line, null);
        line.grnRow.lov = [];
    }

    function fillFromGrn(line, grn) {
        line.ebs_grn_number = grn ? grn.grn_number : null;
        line.ebs_grn_quantity = grn ? grn.grn_quantity : null;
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
        var scan = row.scanValue;
        if (!row.compare || scan === null || scan === undefined || String(scan).trim() === "" || row.ebs === "") {
            return null;
        }
        if (row.compare === "supplier") {
            var scanNtn = digitsOnly(invoice.sc_ntn);
            if (scanNtn !== "" && scanNtn === digitsOnly(findRow(invoice, "ntn").ebs)) {
                return { state: "ok", reason: "Same NTN as the scan" };
            }
            if (companyName(scan) === companyName(row.ebs)) {
                return { state: "ok", reason: "Same name as the scan" };
            }
            return { state: "stop", reason: "Name and NTN differ" };
        }

        var same = false;
        if (row.compare === "digits") {
            same = digitsOnly(scan) === digitsOnly(row.ebs);
        } else if (row.compare === "money") {
            same = Math.abs(Number(scan) - Number(row.ebs)) < 0.005;
        } else {
            same = plainName(scan) === plainName(row.ebs);
        }
        if (same) {
            return { state: "ok", reason: "Same as the scan" };
        }
        return { state: "stop", reason: "Scan: " + row.scan };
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
        var href = App.url("/matching/" + invoice.sc_id);
        var row = App.el("tr", "doc-row");
        row.setAttribute("data-href", href);

        var invoiceCell = App.el("td");
        var link = App.el("a", "doc-row__name", invoice.sc_invoice_no || "-");
        link.href = href;
        invoiceCell.appendChild(link);
        if (invoice.locked_by) {
            var badge = App.createStatusBadge("needs_review", "Open by " + invoice.locked_by);
            badge.classList.add("matching-badge");
            invoiceCell.appendChild(badge);
        }
        if (isSent(invoice)) {
            var sentBadge = App.createStatusBadge(ebsResult(invoice).badge, resultTitle(invoice));
            sentBadge.classList.add("matching-badge");
            invoiceCell.appendChild(sentBadge);
        }
        row.appendChild(invoiceCell);
        row.appendChild(App.el("td", null, invoice.sc_vendor_name || "-"));
        row.appendChild(App.el("td", null, invoice.sc_po_number || "-"));
        row.appendChild(App.el("td", "doc-table__num", money(invoice.sc_value_incl_tax)));

        var openCell = App.el("td");
        var actions = App.el("div", "doc-row__actions");
        actions.appendChild(App.icon("chevron-right", "doc-row__chevron"));
        openCell.appendChild(actions);
        row.appendChild(openCell);
        return row;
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
                message: "Check them, then press Save Matching." });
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
        var title = byId("invoice-title");
        title.textContent = "Invoice " + (currentInvoice.sc_invoice_no || "-");
        byId("invoice-meta").textContent = (currentInvoice.sc_vendor_name || "-") + " · ID " + currentInvoice.sc_id;
        showEbsResult();
        renderHeader();
        renderLines();
        renderTotals();
        showSentState();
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
            var ebsCell = row.lovColumns ? lovCell(row) : shownCell(row);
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
        field.disabled = Boolean(row.loading) || isSent(currentInvoice);
        field.title = row.ebs || "Select";
        field.setAttribute("aria-label", "Oracle EBS " + row.label);
        field.setAttribute("aria-haspopup", "dialog");

        var valueClass = row.ebs ? "lov-field__value" : "lov-field__value lov-field__value--empty";
        field.appendChild(App.el("span", valueClass, row.ebs || "Select"));
        field.appendChild(App.icon("search", "icon--sm"));

        field.addEventListener("click", function () {
            openLov(row, "");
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

    function shownCell(row) {
        var cell = App.el("td");
        var box = App.el("div", "form-input check-table__input check-table__shown", row.ebs);
        box.setAttribute("aria-label", "Oracle EBS " + row.label);
        cell.appendChild(box);
        return cell;
    }

    function colourEbsField(cell, state) {
        var field = cell.querySelector(".lov-field, .check-table__shown");
        if (state === "match") {
            field.classList.add("ebs-match");
        } else if (state === "mismatch") {
            field.classList.add("ebs-mismatch");
        } else if (state === "chosen") {
            field.classList.add("ebs-chosen");
        }
    }

    function checkCell(row) {
        var cell = App.el("td", "check-table__check");
        var result = checkRow(currentInvoice, row);
        if (!result) {
            return cell;
        }
        if (result.state === "ok") {
            cell.appendChild(resultBadge("ok", "Match"));
        } else {
            cell.appendChild(resultBadge("stop", "Not matched"));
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
            if (column.lov === "po") {
                var scannedPo = scannedPoNumber(currentInvoice, line);
                tr.appendChild(colouredLovCell(line.poRow, poState(currentInvoice, line),
                    "PO " + line.poRow.ebs + " is the scanned PO and a PO of the chosen supplier and site",
                    "PO " + line.poRow.ebs + " is not a PO of the chosen supplier and site. Choose one from the list.",
                    "PO " + line.poRow.ebs + " was chosen by hand. The scanned PO is '" + (scannedPo || "none") + "'."));
                return;
            }
            if (column.lov === "po_line") {
                tr.appendChild(colouredLovCell(line.poLineRow, itemState(line),
                    line.ebs_item_description + " has every word of the scanned description",
                    line.ebs_item_description + " does not have every word of the scanned description '" + line.sc_desc +
                        "'. Check it, or choose another PO line from the list."));
                return;
            }
            if (column.lov === "grn") {
                tr.appendChild(lovCell(line.grnRow));
                return;
            }
            if (column.edit) {
                tr.appendChild(numberCell(line, column));
                return;
            }
            tr.appendChild(App.el("td", column.number ? "check-table__num" : null, showValue(column, line[column.key])));
        });
        return tr;
    }

    function numberCell(line, column) {
        var cell = App.el("td");
        var input = App.el("input", "form-input check-table__input check-table__num ebs-edit");
        input.type = "text";
        input.inputMode = "decimal";
        var value = line[column.key];
        input.value = value === null || value === undefined ? "" : String(value);
        input.setAttribute("aria-label", "Oracle EBS " + column.label + ", line " + line.sc_line_no);
        input.dataset.key = column.key;
        input.disabled = isSent(currentInvoice);
        colourNumberBox(input, line, column);
        input.addEventListener("input", function () {
            line[column.key] = input.value;
            colourNumberBox(input, line, column);
            if (FORMULA_INPUTS.indexOf(column.key) !== -1) {
                lineFormulas(line);
                showFormulaResults(input.closest("tr"), line);
            }
            renderTotals();
        });
        cell.appendChild(input);
        return cell;
    }

    function showFormulaResults(tr, line) {
        FORMULA_OUTPUTS.forEach(function (key) {
            var input = tr.querySelector('input[data-key="' + key + '"]');
            if (input) {
                var value = line[key];
                input.value = value === null || value === undefined ? "" : String(value);
                colourNumberBox(input, line, findLineColumn(key));
            }
        });
    }

    function numberState(line, column) {
        var scan = String(line[column.scanKey] === null || line[column.scanKey] === undefined ? "" : line[column.scanKey]).trim();
        var ebs = String(line[column.key] === null || line[column.key] === undefined ? "" : line[column.key]).trim();
        if (scan === "" || ebs === "") {
            return "";
        }
        var scanNumber = Number(scan.replace(/,/g, ""));
        var ebsNumber = Number(ebs.replace(/,/g, ""));
        if (isNaN(scanNumber) || isNaN(ebsNumber)) {
            return "mismatch";
        }
        return Math.abs(scanNumber - ebsNumber) < 0.005 ? "match" : "mismatch";
    }

    function colourNumberBox(input, line, column) {
        var state = numberState(line, column);
        input.classList.remove("ebs-match", "ebs-mismatch");
        input.title = "";
        if (state === "match") {
            input.classList.add("ebs-match");
            input.title = "Same as the scan";
        } else if (state === "mismatch") {
            input.classList.add("ebs-mismatch");
            input.title = "Scan: " + line[column.scanKey];
        }
    }

    function colouredLovCell(row, state, matchTitle, mismatchTitle, chosenTitle) {
        var cell = lovCell(row);
        var field = cell.querySelector(".lov-field");
        colourEbsField(cell, state);
        if (state === "match") {
            field.title = matchTitle;
        } else if (state === "mismatch") {
            field.title = mismatchTitle;
        } else if (state === "chosen") {
            field.title = chosenTitle;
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

        var head = byId("lov-head");
        head.textContent = "";
        row.lovColumns.forEach(function (column) {
            var th = App.el("th", column.number ? "doc-table__num" : null, column.label);
            th.scope = "col";
            head.appendChild(th);
        });

        byId("lov-find").value = findText;
        filterLov();
        for (var i = 0; i < lovShown.length; i++) {
            if (isChosenLovItem(lovShown[i])) {
                lovActive = i;
            }
        }
        drawLovRows();
        var dialog = byId("lov-dialog");
        dialog.style.margin = "";
        dialog.style.left = "";
        dialog.style.top = "";
        dialog.style.right = "";
        dialog.style.bottom = "";
        dialog.showModal();
        byId("lov-find").focus();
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

    function chooseLov(item) {
        lovRow.ebs = item ? lovValue(item) : "";
        if (lovRow.key === "supplier") {
            fillFromSupplier(currentInvoice, item);
        }
        if (lovRow.key === "site") {
            showSiteAddress(currentInvoice);
        }
        if (lovRow.key === "po") {
            fillFromPo(lovRow.line, item);
        }
        if (lovRow.key === "po_line") {
            fillFromPoLine(lovRow.line, item);
        }
        if (lovRow.key === "grn") {
            fillFromGrn(lovRow.line, item);
        }
        byId("lov-dialog").close();
        redrawInvoice();
        if (lovRow.key === "supplier") {
            reloadSites(currentInvoice);
        }
        if (lovRow.key === "supplier" || lovRow.key === "site") {
            reloadPos(currentInvoice);
        }
        if (lovRow.key === "po" && item) {
            reloadPoLines(currentInvoice, lovRow.line, item.po_header_id);
        }
        if (lovRow.key === "po_line" && item) {
            reloadGrns(currentInvoice, lovRow.line, lovRow.line.ebs_po_header_id, item.po_line_id);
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
                if (lovShown.length) {
                    chooseLov(lovShown[lovActive]);
                }
            }
        });

        byId("lov-ok").addEventListener("click", function () {
            if (lovShown.length) {
                chooseLov(lovShown[lovActive]);
            }
        });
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
            App.apiRequest("/api/matching/" + currentInvoice.sc_id + "/lock", { method: "POST" })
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
            navigator.sendBeacon(App.url("/api/matching/" + currentInvoice.sc_id + "/unlock"));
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
    }

    async function saveInvoice() {
        var button = byId("save-button");
        button.disabled = true;
        try {
            await sendMatching();
            currentInvoice = await loadInvoice(currentInvoice.sc_id);
            App.clearMessage(byId("matching-message"));
            renderInvoice();
            App.toast({ type: "success", title: "Matching saved" });
        } finally {
            showSentState();
        }
    }

    async function sendMatching() {
        var row = findRow(currentInvoice, "batch_name");
        var supplierRow = findRow(currentInvoice, "supplier");
        var siteRow = findRow(currentInvoice, "site");
        var currencyRow = findRow(currentInvoice, "currency");
        await App.apiRequest("/api/matching/" + currentInvoice.sc_id, {
            method: "PUT",
            headers: { Accept: "application/json", "Content-Type": "application/json" },
            body: JSON.stringify({ batch_name: row.ebs, vendor_name: supplierRow.ebs,
                vendor_site_code: siteRow.ebs, currency_code: currencyRow.ebs, lines: chosenPoLines() })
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
        byId("save-button").disabled = true;
        byId("transfer-button").disabled = true;
        try {
            await sendMatching();
            await App.apiRequest("/api/matching/" + currentInvoice.sc_id + "/transfer", { method: "POST" });
            currentInvoice = await loadInvoice(currentInvoice.sc_id);
            App.clearMessage(byId("matching-message"));
            renderInvoice();
            var result = ebsResult(currentInvoice);
            App.toast({ type: result.alert, title: result.label, message: requestText(currentInvoice) });
        } finally {
            showSentState();
        }
    }

    /* ---- 11b. Read only ---- */

    function isSent(invoice) {
        return invoice.ebs_transfer_flag === "Y";
    }

    function showSentState() {
        var sent = isSent(currentInvoice);
        byId("save-button").disabled = sent;
        byId("transfer-button").disabled = sent;
        byId("transfer-text").textContent = sent ? "Sent to EBS" : "Transfer to EBS";
        byId("transfer-button").title = sent ? requestText(currentInvoice) : "";
    }

    /* ---- 11c. Result ---- */

    var EBS_RESULTS = {
        SUCCESS: { badge: "saved", alert: "success", label: "EBS Success",
            text: "The invoice is created in EBS Payables." },
        PROCESSING: { badge: "needs_review", alert: "info", label: "EBS Processing",
            text: "EBS has no result yet. Refresh the page to check again." },
        REJECTED: { badge: "failed", alert: "error", label: "EBS Rejected",
            text: "EBS did not take the invoice." },
        FAILED: { badge: "failed", alert: "error", label: "EBS Failed",
            text: "The import request ended without creating the invoice. Check the request log in EBS." }
    };

    function ebsResult(invoice) {
        return EBS_RESULTS[invoice.ebs_status] || EBS_RESULTS.PROCESSING;
    }

    function requestText(invoice) {
        return "Request " + (invoice.ebs_request_id || "-");
    }

    function resultTitle(invoice) {
        return ebsResult(invoice).label + " · " + requestText(invoice);
    }

    function showEbsResult() {
        var box = byId("ebs-result");
        if (!isSent(currentInvoice)) {
            App.clearMessage(box);
            return;
        }
        var result = ebsResult(currentInvoice);
        var text = resultTitle(currentInvoice) + ". " + result.text;
        if (currentInvoice.ebs_status === "REJECTED" && currentInvoice.ebs_reject_reason) {
            text += " Reason: " + currentInvoice.ebs_reject_reason;
        }
        App.showMessage(box, result.alert, text);
    }

    /* ---------------- Start ---------------- */

    if (invoiceId) {
        showInvoice().catch(showError);
    } else {
        showList().catch(showError);
    }
})();
