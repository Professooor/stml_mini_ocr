/* =============================================================================
   Tables of Mini Document Automation (STM_CUST), as given by the database team.

   AP_INV_SCAN_H  one row per invoice        SC_ID       from the sequence AP_INV_SCAN_H_S
   AP_INV_SCAN_L  one row per invoice line   SC_LINE_ID  from the sequence AP_INV_SCAN_L_S, SC_ID = the header row
   The app fills the SC_ columns, ORG_ID, RESP_ID and the TRANSFERRED / WHO columns.
   The other columns (VENDOR_ID, INVOICE_NUM, PO_HEADER_ID ...) stay empty: they are for Oracle EBS, later.
   ============================================================================= */

WHENEVER SQLERROR EXIT SQL.SQLCODE

/* ---------- 1. Header ---------- */
CREATE TABLE STM_CUST.AP_INV_SCAN_H
(
    SC_ID                     NUMBER,
    ORG_ID                    NUMBER (15),
    SET_OF_BOOKS_ID           NUMBER (15),
    RESP_ID                   NUMBER (15),
    BATCH_ID                  NUMBER,
    BATCH_NAME                VARCHAR2 (50 BYTE),
    SC_VENDOR_NAME            VARCHAR2 (240 CHAR),
    VENDOR_NAME               VARCHAR2 (240 CHAR),
    VENDOR_ID                 NUMBER,
    PARTY_ID                  NUMBER,
    SC_NTN                    VARCHAR2 (20 CHAR),
    NTN                       VARCHAR2 (20 CHAR),
    SC_STRN                   VARCHAR2 (30 CHAR),
    STRN                      VARCHAR2 (30 CHAR),
    SC_ADDRESS                VARCHAR2 (500 CHAR),
    SC_CITY                   VARCHAR2 (50 CHAR),
    VENDOR_SITE_CODE          VARCHAR2 (15 BYTE),
    VENDOR_SITE_ID            NUMBER,
    PARTY_SITE_ID             NUMBER,
    SC_PROVINCE               VARCHAR2 (50 CHAR),
    SOURCE                    VARCHAR2 (25),
    INVOICE_TYPE_LOOKUP_CODE  VARCHAR2 (25),
    SC_INVOICE_NO             VARCHAR2 (50 CHAR),
    INVOICE_NUM               VARCHAR2 (50),
    INVOICE_ID                NUMBER,
    SC_INVOICE_DATE           DATE,
    INVOICE_DATE              DATE,
    SC_FBR_INVOICE_NO         VARCHAR2 (100 CHAR),
    SC_PO_NUMBER              VARCHAR2 (50 CHAR),
    PO_NUMBER                 NUMBER,
    PO_HEADER_ID              NUMBER,
    SC_GATE_PASS_NO           VARCHAR2 (50 CHAR),
    SC_CURRENCY_CODE          VARCHAR2 (15 CHAR),
    CURRENCY_CODE             VARCHAR2 (15 BYTE),
    SC_VALUE_EXCL_TAX         NUMBER,
    SC_SALES_TAX              NUMBER,
    SC_VALUE_INCL_TAX         NUMBER,
    INVOICE_AMOUNT            NUMBER,
    SC_TAX_RATE               NUMBER,
    SC_DISCOUNT_AMOUNT        NUMBER,
    SC_FURTHER_TAX            NUMBER,
    SC_QUANTITY               NUMBER,
    SC_DOC_ID                 VARCHAR2 (32 CHAR),
    SC_FIRST_PAGE             NUMBER (5),
    SC_LAST_PAGE              NUMBER (5),
    SC_SOURCE_FILE            VARCHAR2 (260 CHAR),
    EXTRACTION_METHOD         VARCHAR2 (10 CHAR) DEFAULT 'OCR',
    SC_OCR_CONFIDENCE         NUMBER,
    SC_OCR_DPI                NUMBER,
    SC_OCR_COMPLETED_DATE     TIMESTAMP (6),
    TRANSFERRED_BY            NUMBER (15),
    TRANSFERRED_DATE          DATE,
    CREATED_BY                NUMBER (15),
    CREATION_DATE             DATE,
    LAST_UPDATED_BY           NUMBER (15),
    LAST_UPDATE_DATE          DATE,
    LAST_UPDATE_LOGIN         NUMBER (15),
    CONSTRAINT AP_INV_SCAN_H_PK PRIMARY KEY (SC_ID)
);

/* ---------- 2. Lines ---------- */
CREATE TABLE STM_CUST.AP_INV_SCAN_L
(
    SC_ID                     NUMBER,
    SC_LINE_ID                NUMBER,
    SC_LINE_NO                NUMBER,
    SC_PO_NUMBER              VARCHAR2 (50 CHAR),
    SC_DESC                   VARCHAR2 (500 CHAR),
    SC_HS_CODE                VARCHAR2 (12 CHAR),
    SC_UOM                    VARCHAR2 (30 CHAR),
    SC_QUANTITY               NUMBER,
    SC_UNIT_PRICE             NUMBER,
    SC_VALUE_EXCL_TAX         NUMBER,
    SC_TAX_RATE               NUMBER,
    SC_SALES_TAX              NUMBER,
    SC_VALUE_INCL_TAX         NUMBER,
    SC_OCR_CONFIDENCE         NUMBER,
    SC_LINE_SOURCE            VARCHAR2 (10 CHAR) DEFAULT 'OCR',
    SC_SOURCE_PAGE            NUMBER,
    TRANSFERRED_BY            NUMBER,
    TRANSFERRED_DATE          DATE,
    CREATED_BY                NUMBER,
    CREATION_DATE             DATE,
    LAST_UPDATED_BY           NUMBER,
    LAST_UPDATE_DATE          DATE,
    LAST_UPDATE_LOGIN         NUMBER,

    CONSTRAINT AP_INV_SCAN_L_PK PRIMARY KEY (SC_LINE_ID),
    CONSTRAINT AP_INV_SCAN_L_FK1 FOREIGN KEY (SC_ID) REFERENCES STM_CUST.AP_INV_SCAN_H (SC_ID)
);

/* ---------- 3. Sequences: the next SC_ID and SC_LINE_ID ---------- */
CREATE SEQUENCE STM_CUST.AP_INV_SCAN_H_S START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE STM_CUST.AP_INV_SCAN_L_S START WITH 1 INCREMENT BY 1 NOCACHE;
