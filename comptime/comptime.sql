WHENEVER SQLERROR EXIT SQL.SQLCODE

CREATE OR REPLACE PACKAGE comptime_etl AS
    PROCEDURE current_pay_period (
        o_pp_end_year OUT NUMBER, o_pp_num OUT NUMBER, o_pp_year_num OUT VARCHAR2
    );
    PROCEDURE load_daily (
        p_pp_end_year IN NUMBER, p_pp_num IN NUMBER, p_pp_year_num IN VARCHAR2,
        o_rows OUT NUMBER
    );
    PROCEDURE build_counters (p_loaded IN NUMBER, o_details OUT NUMBER);

    FUNCTION is_feed_number (p_value IN VARCHAR2) RETURN NUMBER;
    FUNCTION feed_number (p_value IN VARCHAR2) RETURN NUMBER;
END comptime_etl;
/
SHOW ERRORS PACKAGE comptime_etl

CREATE OR REPLACE PACKAGE BODY comptime_etl AS
    FUNCTION is_feed_number (p_value IN VARCHAR2) RETURN NUMBER IS
        l_number NUMBER;
        e_overflow EXCEPTION;
        PRAGMA EXCEPTION_INIT(e_overflow, -1426);
    BEGIN
        IF REGEXP_LIKE(TRIM(p_value), '^[+-]?([0-9]+([.][0-9]*)?|[.][0-9]+)([eE][+-]?[0-9]+)?$', 'c') THEN
            l_number := TO_NUMBER(TRIM(p_value));
            RETURN 1;
        END IF;
        RETURN 0;
    EXCEPTION
        WHEN INVALID_NUMBER OR VALUE_ERROR OR e_overflow THEN
            RETURN 0;
    END is_feed_number;

    FUNCTION feed_number (p_value IN VARCHAR2) RETURN NUMBER IS
        l_value VARCHAR2(4000) := NULLIF(TRIM(p_value), '*');
    BEGIN
        IF l_value IS NULL THEN
            RETURN NULL;
        END IF;
        IF is_feed_number(l_value) = 0 THEN
            RAISE_APPLICATION_ERROR(-20003, 'Invalid decimal field in Comp Time detail record');
        END IF;
        RETURN TO_NUMBER(l_value);
    END feed_number;

    -- m_COMPTIME_Current_Pay_Period (XML/COMPTIME:526,539-544)
    PROCEDURE current_pay_period (
        o_pp_end_year OUT NUMBER, o_pp_num OUT NUMBER, o_pp_year_num OUT VARCHAR2
    ) IS
    BEGIN
        SELECT pp_end_year, pp_num
          INTO o_pp_end_year, o_pp_num
          FROM histdba.pay_period
         WHERE curr_pp_flag = 'Y';
        o_pp_year_num := TO_CHAR(o_pp_end_year, 'FM9990')
                         || LPAD(TO_CHAR(o_pp_num, 'FM90'), 2, '0');
    EXCEPTION
        WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN
            RAISE_APPLICATION_ERROR(-20001, 'Expected exactly one current pay period');
    END current_pay_period;

    -- m_COMPTIME_Load_COMP_TIME_DAILY_TBL (XML/COMPTIME:313-314,349-350,387-397,415)
    PROCEDURE load_daily (
        p_pp_end_year IN NUMBER, p_pp_num IN NUMBER, p_pp_year_num IN VARCHAR2,
        o_rows OUT NUMBER
    ) IS
        l_bad_shape NUMBER;
    BEGIN
        SELECT COUNT(*) INTO l_bad_shape
          FROM comptime_feed_stage
         WHERE comptime_etl.is_feed_number(ssn) = 1 AND field_count <> 12;
        IF l_bad_shape <> 0 THEN
            RAISE_APPLICATION_ERROR(-20002, 'Comp Time detail record must have 12 fields');
        END IF;

        INSERT INTO comp_time_daily_tbl (
            pp_end_year, pp_num, pp_year_num, ssn, name, current_acct, current_org,
            flsa_status, comp_time_cur_bal, comp_time_year_earned, pp_end_date,
            daily_date_earned, comp_time_rate, comp_time_hours, comp_time_undef
        )
        SELECT p_pp_end_year, p_pp_num, TO_NUMBER(p_pp_year_num), ssn, NULLIF(name, '*'),
               NULLIF(current_acct, '*'), NULLIF(current_org, '*'), NULLIF(flsa_status, '*'),
               comptime_etl.feed_number(comp_time_cur_bal),
               comptime_etl.feed_number(comp_time_year_earned),
               TO_DATE(pp_end_date DEFAULT NULL ON CONVERSION ERROR, 'FXYYYYMMDD'),
               TO_DATE(daily_date_earned DEFAULT NULL ON CONVERSION ERROR, 'FXYYYYMMDD'),
               comptime_etl.feed_number(comp_time_rate),
               comptime_etl.feed_number(comp_time_hours),
               comptime_etl.feed_number(comp_time_undef)
          FROM comptime_feed_stage
         WHERE comptime_etl.is_feed_number(ssn) = 1;
        o_rows := SQL%ROWCOUNT;
    END load_daily;

    -- m_COMPTIME_Build_Message_Counters (XML/COMPTIME:103-116,130,137-140,225-260)
    PROCEDURE build_counters (p_loaded IN NUMBER, o_details OUT NUMBER) IS
        l_started CONSTANT DATE := SYSDATE;
    BEGIN
        SELECT COUNT(ssn) INTO o_details
          FROM comptime_feed_stage
         WHERE comptime_etl.is_feed_number(ssn) = 1;

        IF o_details = 0 OR p_loaded IS NULL OR o_details <> p_loaded THEN
            RAISE_APPLICATION_ERROR(-20004, 'Expected a nonempty detail count matching daily rows loaded');
        END IF;

        INSERT INTO counter_tbl (run_date, process_name, counter_description, counter_value)
        VALUES (l_started, 'm_COMPTIME_Build_Message_Counters',
                'Number of detail records from the COMP TIME file.', o_details);
    END build_counters;
END comptime_etl;
/
SHOW ERRORS PACKAGE BODY comptime_etl

DECLARE
    l_valid NUMBER;
BEGIN
    SELECT COUNT(*) INTO l_valid
      FROM user_objects
     WHERE object_name = 'COMPTIME_ETL'
       AND object_type IN ('PACKAGE', 'PACKAGE BODY') AND status = 'VALID';
    IF l_valid <> 2 THEN
        RAISE_APPLICATION_ERROR(-20005, 'COMPTIME_ETL did not compile');
    END IF;
END;
/
