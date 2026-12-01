CREATE OR REPLACE PROCEDURE APPS.AP_INV_SCAN_POST (
    P_SC_ID           IN  NUMBER,
    P_USER_ID         IN  NUMBER
)
IS
    CURSOR H IS
        SELECT ORG_ID,
               RESP_ID,
               BATCH_NAME,
               VENDOR_ID,
               VENDOR_SITE_ID,
               INVOICE_NUM,
               INVOICE_DATE,
               CURRENCY_CODE,
               EBS_TRANSFER_FLAG,
               CASE
                   WHEN VENDOR_ID      IS NULL THEN 'Supplier'
                   WHEN VENDOR_SITE_ID IS NULL THEN 'Site'
                   WHEN INVOICE_NUM    IS NULL THEN 'Invoice Number'
                   WHEN INVOICE_DATE   IS NULL THEN 'Invoice Date'
                   WHEN CURRENCY_CODE  IS NULL THEN 'Currency'
                   WHEN BATCH_NAME     IS NULL THEN 'Batch Name'
               END AS MISSING_COL
          FROM STM_CUST.AP_INV_SCAN_H
         WHERE SC_ID = P_SC_ID
           FOR UPDATE;

    CURSOR L IS
        SELECT SC_LINE_NO,
               PO_HEADER_ID,
               PO_LINE_ID,
               PO_LINE_LOCATION_ID,
               PO_DISTRIBUTION_ID,
               RCV_TRANSACTION_ID,
               INV_QUANTITY,
               PO_UNIT_PRICE,
               VALUE_EXCL_TAX,
               CASE
                   WHEN    PO_HEADER_ID        IS NULL
                        OR PO_LINE_ID          IS NULL
                        OR PO_LINE_LOCATION_ID IS NULL
                        OR RCV_TRANSACTION_ID  IS NULL
                        OR INV_QUANTITY        IS NULL
                        OR PO_UNIT_PRICE       IS NULL
                        OR VALUE_EXCL_TAX      IS NULL
                   THEN 'Y'
                   ELSE 'N'
               END AS IS_INCOMPLETE
          FROM STM_CUST.AP_INV_SCAN_L
         WHERE SC_ID = P_SC_ID
         ORDER BY SC_LINE_NO;

    HR                        H%ROWTYPE;
    L_CODE_COMBINATION_ID     NUMBER := 1971;
    L_INVOICE_ID              NUMBER;
    L_INVOICE_AMOUNT          NUMBER;
    L_LINE_COUNT              NUMBER;
    L_IN_INTERFACE            NUMBER;
    L_IN_PAYABLES             NUMBER;
    L_REQUEST_ID              NUMBER;
    L_REQUEST_FAILED          NUMBER;
    L_FAIL_MESSAGE            VARCHAR2 (4000);
    L_DONE                    BOOLEAN;
    L_PHASE                   VARCHAR2 (80);
    L_STATUS                  VARCHAR2 (80);
    L_DEV_PHASE               VARCHAR2 (80);
    L_DEV_STATUS              VARCHAR2 (80);
    L_MESSAGE                 VARCHAR2 (4000);
BEGIN
    /* ---------- 1. Read the scanned invoice ---------- */
    OPEN H;
    FETCH H INTO HR;

    IF H%NOTFOUND THEN
        CLOSE H;
        RAISE_APPLICATION_ERROR (-20001, 'Invoice ' || P_SC_ID || ' was not found.');
    END IF;

    CLOSE H;

    /* ---------- 2. Checks on the header ---------- */
    IF HR.EBS_TRANSFER_FLAG = 'Y' THEN
        RAISE_APPLICATION_ERROR (-20002, 'This invoice was already sent to EBS.');
    END IF;

    IF HR.MISSING_COL IS NOT NULL THEN
        RAISE_APPLICATION_ERROR (-20003, 'Fill the EBS ' || HR.MISSING_COL || ', then press Save Matching.');
    END IF;

    /* ---------- 3. Is this supplier invoice number already in EBS? ---------- */
    SELECT COUNT (*)
      INTO L_IN_INTERFACE
      FROM APPS.AP_INVOICES_INTERFACE
     WHERE VENDOR_ID            = HR.VENDOR_ID
       AND INVOICE_NUM          = HR.INVOICE_NUM
       AND ORG_ID               = HR.ORG_ID
       AND NVL (STATUS, 'NEW') <> 'REJECTED';

    SELECT COUNT (*)
      INTO L_IN_PAYABLES
      FROM APPS.AP_INVOICES_ALL
     WHERE VENDOR_ID   = HR.VENDOR_ID
       AND INVOICE_NUM = HR.INVOICE_NUM
       AND ORG_ID      = HR.ORG_ID;

    IF L_IN_INTERFACE > 0 OR L_IN_PAYABLES > 0 THEN
        RAISE_APPLICATION_ERROR (-20005, 'Invoice ' || HR.INVOICE_NUM || ' of this supplier is already in EBS.');
    END IF;

    /* ---------- 4. Line count and invoice amount ---------- */
    SELECT COUNT (*),
           SUM (VALUE_EXCL_TAX)
      INTO L_LINE_COUNT,
           L_INVOICE_AMOUNT
      FROM STM_CUST.AP_INV_SCAN_L
     WHERE SC_ID = P_SC_ID;

    IF L_LINE_COUNT = 0 THEN
        RAISE_APPLICATION_ERROR (-20006, 'This invoice has no lines.');
    END IF;

    /* ---------- 5. Interface header ---------- */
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
        ATTRIBUTE_CATEGORY,
        CREATED_BY,
        CREATION_DATE,
        LAST_UPDATED_BY,
        LAST_UPDATE_DATE
    )
    VALUES (
        L_INVOICE_ID,
        HR.INVOICE_NUM,
        'STANDARD',
        HR.INVOICE_DATE,
        HR.INVOICE_DATE,
        HR.VENDOR_ID,
        HR.VENDOR_SITE_ID,
        L_CODE_COMBINATION_ID,
        L_INVOICE_AMOUNT,
        TO_CHAR (L_INVOICE_ID),
        'INVOICE UPLOAD',
        HR.ORG_ID,
        10008,
        'SALE COM LOC',
        HR.INVOICE_NUM,
        HR.INVOICE_NUM,
        HR.INVOICE_DATE,
        HR.CURRENCY_CODE,
        'None',
        P_USER_ID,
        SYSDATE,
        P_USER_ID,
        SYSDATE
    );

    /* ---------- 6. Interface lines, matched to the receipt ---------- */
    FOR LR IN L LOOP
        IF LR.IS_INCOMPLETE = 'Y' THEN
            RAISE_APPLICATION_ERROR (-20007, 'Fill every EBS column (PO, PO line, GRN, quantity, rate, value) on line '
                                             || LR.SC_LINE_NO || ', then press Save Matching.');
        END IF;

        INSERT INTO APPS.AP_INVOICE_LINES_INTERFACE (
            INVOICE_ID,
            INVOICE_LINE_ID,
            LINE_NUMBER,
            LINE_TYPE_LOOKUP_CODE,
            AMOUNT,
            ACCOUNTING_DATE,
            ORG_ID,
            PO_HEADER_ID,
            PO_LINE_ID,
            PO_LINE_LOCATION_ID,
            PO_DISTRIBUTION_ID,
            QUANTITY_INVOICED,
            UNIT_PRICE,
            MATCH_OPTION,
            RCV_TRANSACTION_ID,
            CREATED_BY,
            CREATION_DATE,
            LAST_UPDATED_BY,
            LAST_UPDATE_DATE
        )
        VALUES (
            L_INVOICE_ID,
            APPS.AP_INVOICE_LINES_INTERFACE_S.NEXTVAL,
            LR.SC_LINE_NO,
            'ITEM',
            LR.VALUE_EXCL_TAX,
            HR.INVOICE_DATE,
            HR.ORG_ID,
            LR.PO_HEADER_ID,
            LR.PO_LINE_ID,
            LR.PO_LINE_LOCATION_ID,
            LR.PO_DISTRIBUTION_ID,
            LR.INV_QUANTITY,
            LR.PO_UNIT_PRICE,
            'R',
            LR.RCV_TRANSACTION_ID,
            P_USER_ID,
            SYSDATE,
            P_USER_ID,
            SYSDATE
        );
    END LOOP;

    /* ---------- 7. Submit the import ---------- */
    FND_GLOBAL.APPS_INITIALIZE (
        USER_ID      => P_USER_ID,
        RESP_ID      => HR.RESP_ID,
        RESP_APPL_ID => 200
    );

    FND_REQUEST.SET_ORG_ID (HR.ORG_ID);

    L_REQUEST_ID := FND_REQUEST.SUBMIT_REQUEST (
        APPLICATION => 'SQLAP',
        PROGRAM     => 'APXIIMPT',
        DESCRIPTION => 'Payables Open Interface Import',
        START_TIME  => NULL,
        SUB_REQUEST => FALSE,
        ARGUMENT1   => HR.ORG_ID,
        ARGUMENT2   => 'INVOICE UPLOAD',
        ARGUMENT3   => TO_CHAR (L_INVOICE_ID),
        ARGUMENT4   => HR.BATCH_NAME
    );

    IF L_REQUEST_ID = 0 THEN
        RAISE_APPLICATION_ERROR (-20008, 'The import request could not be submitted: ' || FND_MESSAGE.GET);
    END IF;

    /* ---------- 8. Mark the scanned invoice as sent ---------- */
    UPDATE STM_CUST.AP_INV_SCAN_H
       SET EBS_TRANSFER_FLAG = 'Y',
           EBS_INTERFACE_ID  = L_INVOICE_ID,
           EBS_REQUEST_ID    = L_REQUEST_ID,
           LAST_UPDATED_BY   = P_USER_ID,
           LAST_UPDATE_DATE  = SYSDATE
     WHERE SC_ID = P_SC_ID;

    COMMIT;

    /* ---------- 9. Wait for the import, then save its errors ---------- */
    BEGIN
        L_DONE := FND_CONCURRENT.WAIT_FOR_REQUEST (
            REQUEST_ID => L_REQUEST_ID,
            INTERVAL   => 2,
            MAX_WAIT   => 120,
            PHASE      => L_PHASE,
            STATUS     => L_STATUS,
            DEV_PHASE  => L_DEV_PHASE,
            DEV_STATUS => L_DEV_STATUS,
            MESSAGE    => L_MESSAGE
        );

        /* ---------- Header errors ---------- */
        UPDATE STM_CUST.AP_INV_SCAN_H
           SET (EBS_ERROR_CODE, EBS_ERROR_MESSAGE) =
               (SELECT LISTAGG (R.REJECT_LOOKUP_CODE, ', ')
                           WITHIN GROUP (ORDER BY R.REJECT_LOOKUP_CODE),
                       LISTAGG (NVL (LC.DESCRIPTION, R.REJECT_LOOKUP_CODE), '; ')
                           WITHIN GROUP (ORDER BY R.REJECT_LOOKUP_CODE)
                  FROM APPS.AP_INTERFACE_REJECTIONS R,
                       APPS.AP_LOOKUP_CODES LC
                 WHERE R.PARENT_TABLE     = 'AP_INVOICES_INTERFACE'
                   AND R.PARENT_ID        = L_INVOICE_ID
                   AND LC.LOOKUP_TYPE (+) = 'REJECT CODE'
                   AND LC.LOOKUP_CODE (+) = R.REJECT_LOOKUP_CODE)
         WHERE SC_ID = P_SC_ID;

        /* ---------- The request itself failed ---------- */
        SELECT COUNT (*),
               MAX (NVL (COMPLETION_TEXT, 'The import request failed.'))
          INTO L_REQUEST_FAILED,
               L_FAIL_MESSAGE
          FROM APPS.FND_CONCURRENT_REQUESTS
         WHERE REQUEST_ID  = L_REQUEST_ID
           AND PHASE_CODE  = 'C'
           AND STATUS_CODE IN ('E', 'X', 'D');

        IF L_REQUEST_FAILED > 0 THEN
            UPDATE STM_CUST.AP_INV_SCAN_H
               SET EBS_ERROR_CODE    = 'REQUEST_FAILED',
                   EBS_ERROR_MESSAGE = L_FAIL_MESSAGE
             WHERE SC_ID = P_SC_ID;
        END IF;

        /* ---------- Line errors ---------- */
        UPDATE STM_CUST.AP_INV_SCAN_L SL
           SET (SL.EBS_ERROR_CODE, SL.EBS_ERROR_MESSAGE) =
               (SELECT LISTAGG (R.REJECT_LOOKUP_CODE, ', ')
                           WITHIN GROUP (ORDER BY R.REJECT_LOOKUP_CODE),
                       LISTAGG (NVL (LC.DESCRIPTION, R.REJECT_LOOKUP_CODE), '; ')
                           WITHIN GROUP (ORDER BY R.REJECT_LOOKUP_CODE)
                  FROM APPS.AP_INVOICE_LINES_INTERFACE LI,
                       APPS.AP_INTERFACE_REJECTIONS R,
                       APPS.AP_LOOKUP_CODES LC
                 WHERE LI.INVOICE_ID      = L_INVOICE_ID
                   AND LI.LINE_NUMBER     = SL.SC_LINE_NO
                   AND R.PARENT_TABLE     = 'AP_INVOICE_LINES_INTERFACE'
                   AND R.PARENT_ID        = LI.INVOICE_LINE_ID
                   AND LC.LOOKUP_TYPE (+) = 'REJECT CODE'
                   AND LC.LOOKUP_CODE (+) = R.REJECT_LOOKUP_CODE)
         WHERE SL.SC_ID = P_SC_ID;

        COMMIT;
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK;
    END;

EXCEPTION
    WHEN OTHERS THEN
        ROLLBACK;
        RAISE;
END AP_INV_SCAN_POST;
/

GRANT EXECUTE ON APPS.AP_INV_SCAN_POST TO STM_CUST;
