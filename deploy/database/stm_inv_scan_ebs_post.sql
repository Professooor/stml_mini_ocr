/* =============================================================================
   Transfer to EBS: send one matched scanned invoice to Oracle Payables.

   The "Transfer to EBS" button on the Matching page calls APPS.AP_INV_SCAN_IMPORT (sc_id, user_id).
   The procedure:
     - checks the invoice (found, not sent before, EBS header filled, not already in EBS, every line matched)
     - INSERTs it into AP_INVOICES_INTERFACE and AP_INVOICE_LINES_INTERFACE
       (each line matched to its receipt: RCV_TRANSACTION_ID, match option R = 3-way match)
     - submits Payables Open Interface Import once, for this invoice only
     - marks the scanned invoice as sent: EBS_TRANSFER_FLAG = 'Y', EBS_INTERFACE_ID, EBS_REQUEST_ID
   Something wrong -> nothing is sent (ROLLBACK), and the error text (ORA-20001 ... ORA-20008)
   goes back to the app, which shows it to the user.

   Run in TOAD, step by step, first on TEST:
     Step 1  as STM_CUST : the three EBS_ columns, and the grants for APPS
     Step 2  as APPS     : the procedure, and the grant for STM_CUST
     Step 3  as APPS     : a test with one matched invoice

   Confirm with the EBS team: 1971 (liability account), 10008 (terms), 'SALE COM LOC',
   'INVOICE UPLOAD' (source), GL date = invoice date, and how tax goes to EBS
   (only ITEM lines with the value excl. tax are sent).
   ============================================================================= */


/* =============================================================================
   Step 1: run as STM_CUST (the owner of the AP_INV_SCAN tables)
   ============================================================================= */

-- Was the invoice sent to EBS?
-- (TRANSFERRED_BY / TRANSFERRED_DATE cannot tell: the app fills them when the bill is posted to matching.)
ALTER TABLE STM_CUST.AP_INV_SCAN_H ADD (
    EBS_TRANSFER_FLAG         VARCHAR2 (1),     -- 'Y' = sent to EBS, empty = not sent yet
    EBS_INTERFACE_ID          NUMBER,           -- AP_INVOICES_INTERFACE.INVOICE_ID: finds a rejection reason
    EBS_REQUEST_ID            NUMBER            -- the Payables Open Interface Import request
);

-- The procedure lives in APPS: it reads both tables and marks the header as sent.
GRANT SELECT, UPDATE ON STM_CUST.AP_INV_SCAN_H TO APPS;
GRANT SELECT         ON STM_CUST.AP_INV_SCAN_L TO APPS;


/* =============================================================================
   Step 2: run as APPS
   ============================================================================= */

CREATE OR REPLACE PROCEDURE APPS.AP_INV_SCAN_IMPORT (
    -- Org, responsibility, supplier ... come from AP_INV_SCAN_H, and the request id is written to
    -- AP_INV_SCAN_H.EBS_REQUEST_ID (the app reads it from there). Only these are not in the table:
    P_SC_ID           IN  NUMBER,       -- the invoice of STM_CUST.AP_INV_SCAN_H
    P_USER_ID         IN  NUMBER        -- the user who presses "Transfer to EBS": only the app knows who it is
)
IS
    -- The header. FOR UPDATE: a second click waits here until the first one has finished,
    -- then it finds EBS_TRANSFER_FLAG = 'Y' and stops, so EBS never gets the invoice twice.
    CURSOR H IS
        SELECT ORG_ID,
               RESP_ID,
               BATCH_NAME,
               VENDOR_ID,
               VENDOR_SITE_ID,
               INVOICE_NUM,
               INVOICE_DATE,
               CURRENCY_CODE,
               EBS_TRANSFER_FLAG
          FROM STM_CUST.AP_INV_SCAN_H
         WHERE SC_ID = P_SC_ID
           FOR UPDATE;

    -- The lines, with only the columns we send
    CURSOR L IS
        SELECT SC_LINE_NO,
               PO_HEADER_ID,
               PO_LINE_ID,
               PO_LINE_LOCATION_ID,
               PO_DISTRIBUTION_ID,
               RCV_TRANSACTION_ID,
               INV_QUANTITY,
               PO_UNIT_PRICE,
               VALUE_EXCL_TAX
          FROM STM_CUST.AP_INV_SCAN_L
         WHERE SC_ID = P_SC_ID
         ORDER BY SC_LINE_NO;

    L_CODE_COMBINATION_ID     NUMBER := 1971;       -- liability account (ACCTS_PAY_CODE_COMBINATION_ID)
    L_INVOICE_ID              NUMBER;               -- the new AP_INVOICES_INTERFACE.INVOICE_ID
    L_INVOICE_AMOUNT          NUMBER;               -- the sum of the lines
    L_REQUEST_ID              NUMBER;               -- the import request
    L_FOUND                   NUMBER;               -- a count: header found, invoice already in EBS, lines
    L_MISSING                 VARCHAR2 (200);       -- the empty EBS header columns: "Site, Invoice Date"
    L_BAD_LINES               VARCHAR2 (4000);      -- the lines with an empty EBS column: "2, 4"
BEGIN
    /* ---------- The invoice must be there ---------- */
    SELECT COUNT (*)
      INTO L_FOUND
      FROM STM_CUST.AP_INV_SCAN_H
     WHERE SC_ID = P_SC_ID;

    IF L_FOUND = 0 THEN
        RAISE_APPLICATION_ERROR (-20001, 'Invoice ' || P_SC_ID || ' was not found.');
    END IF;

    FOR HR IN H LOOP

        /* ---------- Check 1: sent before? ---------- */
        IF HR.EBS_TRANSFER_FLAG = 'Y' THEN
            RAISE_APPLICATION_ERROR (-20002, 'This invoice was already sent to EBS.');
        END IF;

        /* ---------- Check 2: every EBS header column filled ---------- */
        -- An empty EBS column is never filled from the scan: the invoice is not sent.
        L_MISSING := NULL;
        IF HR.VENDOR_ID IS NULL THEN
            L_MISSING := L_MISSING || ', Supplier';
        END IF;
        IF HR.VENDOR_SITE_ID IS NULL THEN
            L_MISSING := L_MISSING || ', Site';
        END IF;
        IF HR.INVOICE_NUM IS NULL THEN
            L_MISSING := L_MISSING || ', Invoice Number';
        END IF;
        IF HR.INVOICE_DATE IS NULL THEN
            L_MISSING := L_MISSING || ', Invoice Date';
        END IF;
        IF HR.CURRENCY_CODE IS NULL THEN
            L_MISSING := L_MISSING || ', Currency';
        END IF;
        IF HR.BATCH_NAME IS NULL THEN
            L_MISSING := L_MISSING || ', Batch Name';
        END IF;
        IF L_MISSING IS NOT NULL THEN
            -- SUBSTR (..., 3) drops the first ", "
            RAISE_APPLICATION_ERROR (-20003, 'Fill the EBS ' || SUBSTR (L_MISSING, 3) || ', then press Save Matching.');
        END IF;

        /* ---------- Check 3: the same supplier invoice number already in EBS? ---------- */
        -- Waiting in the interface (not rejected), or already an invoice in Payables.
        SELECT COUNT (*)
          INTO L_FOUND
          FROM APPS.AP_INVOICES_INTERFACE
         WHERE VENDOR_ID           = HR.VENDOR_ID
           AND INVOICE_NUM         = HR.INVOICE_NUM
           AND ORG_ID              = HR.ORG_ID
           AND NVL (STATUS, 'NEW') <> 'REJECTED';

        IF L_FOUND = 0 THEN
            SELECT COUNT (*)
              INTO L_FOUND
              FROM APPS.AP_INVOICES_ALL
             WHERE VENDOR_ID   = HR.VENDOR_ID
               AND INVOICE_NUM = HR.INVOICE_NUM
               AND ORG_ID      = HR.ORG_ID;
        END IF;

        IF L_FOUND > 0 THEN
            RAISE_APPLICATION_ERROR (-20005, 'Invoice ' || HR.INVOICE_NUM || ' of this supplier is already in EBS.');
        END IF;

        /* ---------- The invoice has lines, and their sum ---------- */
        -- The invoice amount = the sum of the lines we send, so header and lines are the same in EBS.
        SELECT COUNT (*),
               SUM (VALUE_EXCL_TAX)
          INTO L_FOUND,
               L_INVOICE_AMOUNT
          FROM STM_CUST.AP_INV_SCAN_L
         WHERE SC_ID = P_SC_ID;

        IF L_FOUND = 0 THEN
            RAISE_APPLICATION_ERROR (-20006, 'This invoice has no lines.');
        END IF;

        /* ---------- The interface header ---------- */
        -- One new id, used for the header, the lines and the group (no CURRVAL needed)
        SELECT APPS.AP_INVOICES_INTERFACE_S.NEXTVAL
          INTO L_INVOICE_ID
          FROM DUAL;

        INSERT INTO APPS.AP_INVOICES_INTERFACE (
            INVOICE_ID,
            INVOICE_NUM,
            INVOICE_TYPE_LOOKUP_CODE,
            INVOICE_DATE,
            GL_DATE,
            VENDOR_ID,
            VENDOR_SITE_ID,
            ACCTS_PAY_CODE_COMBINATION_ID,
            INVOICE_AMOUNT,
            GROUP_ID,
            SOURCE,
            ORG_ID,
            TERMS_ID,
            DOC_CATEGORY_CODE,
            ATTRIBUTE9,
            SUPPLIER_TAX_INVOICE_NUMBER,
            SUPPLIER_TAX_INVOICE_DATE,
            INVOICE_CURRENCY_CODE,
            --EXCHANGE_RATE_TYPE,
            --EXCHANGE_RATE,
            --EXCHANGE_DATE,
            ATTRIBUTE_CATEGORY,
            CREATED_BY,
            CREATION_DATE,
            LAST_UPDATED_BY,
            LAST_UPDATE_DATE
        )
        VALUES (
            L_INVOICE_ID,                   -- was AP_INVOICES_INTERFACE_S.NEXTVAL
            HR.INVOICE_NUM,                 --I.TRX_NUMBER
            'STANDARD',
            HR.INVOICE_DATE,                --I.TRX_DATE --<invoice date>
            HR.INVOICE_DATE,                --I.TRX_DATE --<invoice date>  (GL date = invoice date)
            HR.VENDOR_ID,                   --I.VENDOR_ID --<vendor_id validated against po_vendors.vendor_id>
            HR.VENDOR_SITE_ID,              --I.VENDOR_SITE_ID --<vendor_site_id validated against po_vendor_sites.vendor_site_id>
            L_CODE_COMBINATION_ID,          --I.GL_LAB_CODE_ID
            L_INVOICE_AMOUNT,               --I.COMMISION_AMT --<invoice_amount> = the sum of the lines
            TO_CHAR (L_INVOICE_ID),         --GROUP_ID: only this invoice
            'INVOICE UPLOAD',               -- It can be retrieved by the following query
                                            --(SELECT LOOKUP_CODE
                                            --   FROM AP_LOOKUP_CODES
                                            --  WHERE LOOKUP_TYPE = 'SOURCE')
            HR.ORG_ID,                      --PORG
            10008,                          --TERMS_ID
            'SALE COM LOC',                 --i.DOC_CAT_CODE --'OTHER INV'
            HR.INVOICE_NUM,                 --I.TRX_NUMBER  -- SUPPLIER_TAX_INVOICE_NUMBER IN HEADER DFF
            HR.INVOICE_NUM,                 --I.TRX_NUMBER  -- SUPPLIER_TAX_INVOICE_NUMBER
            HR.INVOICE_DATE,                --I.TRX_DATE    -- SUPPLIER_TAX_INVOICE_DATE (was '05-JUN-2026')
            HR.CURRENCY_CODE,               --I.INVOICE_CURRENCY_CODE (was 'PKR')
            --,I.EXCHANGE_RATE_TYPE
            --,I.EXCHANGE_RATE
            --,I.EXCHANGE_DATE
            'None',
            P_USER_ID,
            SYSDATE,
            P_USER_ID,
            SYSDATE
        );

        /* ---------- The interface lines: matched to the receipt (match option R) ---------- */
        -- One simple loop: a line with an empty EBS column is not inserted, only remembered ("2, 4").
        -- After the loop: any such line -> error, and the EXCEPTION part rolls back everything of this invoice.
        L_BAD_LINES := NULL;

        FOR LR IN L LOOP
            IF    LR.PO_HEADER_ID        IS NULL
               OR LR.PO_LINE_ID          IS NULL
               OR LR.PO_LINE_LOCATION_ID IS NULL
               OR LR.RCV_TRANSACTION_ID  IS NULL
               OR LR.INV_QUANTITY        IS NULL
               OR LR.PO_UNIT_PRICE       IS NULL
               OR LR.VALUE_EXCL_TAX      IS NULL THEN

                IF L_BAD_LINES IS NULL THEN
                    L_BAD_LINES := TO_CHAR (LR.SC_LINE_NO);
                ELSE
                    L_BAD_LINES := L_BAD_LINES || ', ' || LR.SC_LINE_NO;
                END IF;

            ELSE
                INSERT INTO APPS.AP_INVOICE_LINES_INTERFACE (
                    INVOICE_ID,
                    INVOICE_LINE_ID,
                    LINE_NUMBER,
                    LINE_TYPE_LOOKUP_CODE,
                    AMOUNT,
                    ACCOUNTING_DATE,
                    --DIST_CODE_COMBINATION_ID,
                    ORG_ID,
                    --AWT_GROUP_ID,
                    -------------   for Matching Working
                                                --  LINE_SOURCE                 HEADER MATCH
                    PO_HEADER_ID,               --  PO_HEADER_ID
                    --PO_NUMBER
                    PO_LINE_ID,                 --  PO_LINE_ID
                    --PO_LINE_NUMBER
                    PO_LINE_LOCATION_ID,        --  PO_LINE_LOCATION_ID
                    --PO_SHIPMENT_NUM
                    PO_DISTRIBUTION_ID,         --  PO_DISTRIBUTION_ID
                    --PO_DISTRIBUTION_NUM
                    --PO_UNIT_OF_MEASURE        --  UNIT_MEAS_LOOKUP_CODE       Pieces
                    QUANTITY_INVOICED,          --  QUANTITY_INVOICED
                    --SHIP_TO_LOCATION_CODE
                    UNIT_PRICE,                 --  UNIT_PRICE                  49500
                    --RECEIPT_NUMBER,           -- not sent: RCV_TRANSACTION_ID below finds the receipt
                    --RECEIPT_LINE_NUMBER,      -- not sent: it is the receipt line, not the PO line number
                    MATCH_OPTION,               --  MATCH_TYPE                  ITEM_TO_RECEIPT
                    RCV_TRANSACTION_ID,         --  RCV_TRANSACTION_ID
                                                --  RCV_SHIPMENT_LINE_ID        7561576
                    CREATED_BY,
                    CREATION_DATE,
                    LAST_UPDATED_BY,
                    LAST_UPDATE_DATE
                )
                VALUES (
                    L_INVOICE_ID,               -- was AP_INVOICES_INTERFACE_S.CURRVAL
                    APPS.AP_INVOICE_LINES_INTERFACE_S.NEXTVAL,
                    LR.SC_LINE_NO,              --,I.LINE_NUMBER --<some unique_number>
                    'ITEM',                     --<ITEM>/<FREIGHT>/<TAX>
                    LR.VALUE_EXCL_TAX,          --I.AMOUNT --<line_amount> sum of line_amount should always be equal to invoice_amount
                    HR.INVOICE_DATE,            --I.TRX_DATE
                    --'60286',                  --'<account code>'
                    --1091,                     --i.GL_EXP_CODE_ID 11-077-36005904-077-00000-00000-00000-00000 Inventory AP Accrual
                    HR.ORG_ID,                  --PORG
                    --I.AWT_GROUP_ID,
                    -------
                    LR.PO_HEADER_ID,            --PO_HEADER_ID
                    --PO_NUMBER
                    LR.PO_LINE_ID,              --PO_LINE_ID
                    --PO_LINE_NUMBER
                    LR.PO_LINE_LOCATION_ID,     --LINE_LOCATION_ID
                    --PO_SHIPMENT_NUM
                    LR.PO_DISTRIBUTION_ID,      --PO_DISTRIBUTION_ID (empty = EBS spreads it over the distributions)
                    LR.INV_QUANTITY,            --QUANTITY_INVOICED: the invoice qty ("EBS Quantity"), was GRN_QUANTITY
                    LR.PO_UNIT_PRICE,           --UNIT_PRICE
                    --I.GRN_NUMBER,             --RECEIPT_NUMBER
                    --I.PO_LINE_NUMBER,         --RSL.LINE_NUM RECEIPT_LINE_NUMBER
                    'R',                        --MATCH_OPTION
                    LR.RCV_TRANSACTION_ID,      --RCV_TRANSACTION_ID: the GRN row chosen on the Matching page
                    P_USER_ID,
                    SYSDATE,
                    P_USER_ID,
                    SYSDATE
                );
            END IF;
        END LOOP;

        IF L_BAD_LINES IS NOT NULL THEN
            RAISE_APPLICATION_ERROR (-20007, 'Fill every EBS column (PO, PO line, GRN, quantity, rate, value) on line(s) '
                                             || L_BAD_LINES || ', then press Save Matching.');
        END IF;

        /* ---------- Submit the import ONCE, after all the lines are in ---------- */
        -- Initialize EBS Session
        FND_GLOBAL.APPS_INITIALIZE (
            USER_ID      => P_USER_ID,          --6634, the user who presses "Transfer to EBS" (was h.CREATED_BY)
            RESP_ID      => HR.RESP_ID,         -- Payables Responsibility ID: the one saved with the invoice (was 50780)
            RESP_APPL_ID => 200                 -- Payables
        );

        -- Set Operating Unit
        FND_REQUEST.SET_ORG_ID (HR.ORG_ID);    -- the org of the invoice

        -- Submit Payables Open Interface Import
        L_REQUEST_ID := FND_REQUEST.SUBMIT_REQUEST (
            APPLICATION => 'SQLAP',
            PROGRAM     => 'APXIIMPT',
            DESCRIPTION => 'Payables Open Interface Import',
            START_TIME  => NULL,
            SUB_REQUEST => FALSE,
            ARGUMENT1   => HR.ORG_ID,               --ORG_ID
            ARGUMENT2   => 'INVOICE UPLOAD',        --SOURCE
            ARGUMENT3   => TO_CHAR (L_INVOICE_ID),  --GROUP ID
            ARGUMENT4   => HR.BATCH_NAME            --BATCH_NAME
        );

        IF L_REQUEST_ID = 0 THEN
            DBMS_OUTPUT.PUT_LINE ('Request Submission Failed');
            -- FND_MESSAGE.GET gives the message only once: it goes in the error, which the app shows
            RAISE_APPLICATION_ERROR (-20008, 'The import request could not be submitted: ' || FND_MESSAGE.GET);
        END IF;

        DBMS_OUTPUT.PUT_LINE ('Concurrent Request ID: ' || L_REQUEST_ID);

        /* ---------- Mark the scanned invoice as sent ---------- */
        UPDATE STM_CUST.AP_INV_SCAN_H
           SET EBS_TRANSFER_FLAG        = 'Y',
               EBS_INTERFACE_ID         = L_INVOICE_ID,
               EBS_REQUEST_ID           = L_REQUEST_ID,
               LAST_UPDATED_BY          = P_USER_ID,
               LAST_UPDATE_DATE         = SYSDATE
         WHERE SC_ID = P_SC_ID;
    END LOOP;

    -- After the loop, not inside it: a COMMIT inside a FOR UPDATE cursor loop gives
    -- ORA-01002 (fetch out of sequence) when the loop fetches again.
    COMMIT;                                     -- interface rows, the request and the mark: all together

EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;                               -- nothing half-sent stays behind
        RAISE;                                  -- the app shows the error text to the user
END AP_INV_SCAN_IMPORT;
/

-- The app connects as STM_CUST and calls the procedure.
GRANT EXECUTE ON APPS.AP_INV_SCAN_IMPORT TO STM_CUST;


/* =============================================================================
   Step 3: test as APPS, with one matched invoice (put your own SC_ID and USER_ID)
   ============================================================================= */

-- 3a. Did the procedure compile? STATUS must be VALID.
SELECT OBJECT_NAME, STATUS
  FROM ALL_OBJECTS
 WHERE OWNER       = 'APPS'
   AND OBJECT_NAME = 'AP_INV_SCAN_IMPORT';

-- 3b. Compile errors (only when STATUS is INVALID)
SELECT LINE, POSITION, TEXT
  FROM ALL_ERRORS
 WHERE OWNER = 'APPS'
   AND NAME  = 'AP_INV_SCAN_IMPORT'
 ORDER BY SEQUENCE;

-- 3c. Send invoice 11 as user 6634 (TOAD: switch on DBMS Output to see "Concurrent Request ID")
BEGIN
    APPS.AP_INV_SCAN_IMPORT (11, 6634);
END;
/

-- 3d. The mark and the request
SELECT SC_ID, EBS_TRANSFER_FLAG, EBS_INTERFACE_ID, EBS_REQUEST_ID
  FROM STM_CUST.AP_INV_SCAN_H
 WHERE SC_ID = 11;

-- 3e. Did the import take it? STATUS: PROCESSED = done, REJECTED = see 3f
SELECT INVOICE_ID, INVOICE_NUM, INVOICE_AMOUNT, STATUS
  FROM APPS.AP_INVOICES_INTERFACE
 WHERE INVOICE_ID = (SELECT EBS_INTERFACE_ID FROM STM_CUST.AP_INV_SCAN_H WHERE SC_ID = 11);

-- 3f. Why it was rejected (header and lines)
SELECT R.PARENT_TABLE, R.REJECT_LOOKUP_CODE
  FROM APPS.AP_INTERFACE_REJECTIONS R
 WHERE (R.PARENT_TABLE = 'AP_INVOICES_INTERFACE'
        AND R.PARENT_ID = (SELECT EBS_INTERFACE_ID FROM STM_CUST.AP_INV_SCAN_H WHERE SC_ID = 11))
    OR (R.PARENT_TABLE = 'AP_INVOICE_LINES_INTERFACE'
        AND R.PARENT_ID IN (SELECT LI.INVOICE_LINE_ID
                              FROM APPS.AP_INVOICE_LINES_INTERFACE LI
                             WHERE LI.INVOICE_ID = (SELECT EBS_INTERFACE_ID
                                                      FROM STM_CUST.AP_INV_SCAN_H
                                                     WHERE SC_ID = 11)));

-- 3g. Send the same invoice again on TEST after a rejection: empty the mark first
-- UPDATE STM_CUST.AP_INV_SCAN_H
--    SET EBS_TRANSFER_FLAG = NULL, EBS_INTERFACE_ID = NULL, EBS_REQUEST_ID = NULL
--  WHERE SC_ID = 11;
-- COMMIT;
