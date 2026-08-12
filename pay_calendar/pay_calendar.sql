-- pay_calendar.sql
--
-- Oracle-native replacement for the Informatica PowerCenter workflow
-- wf_Pay_Calendar (see XML/Pay_Calendar).
--
-- All data logic for the workflow lives here; run_pay_calendar.py only
-- orchestrates the connection, the transaction, parameter passing and email.
--
-- Install with:
--     sqlplus user/password@db @pay_calendar.sql
--
-- The procedures never commit or roll back: transaction control belongs to the
-- caller, so a failed verification can discard the whole run the way the
-- original workflow stopped before reaching the email task.

CREATE OR REPLACE PACKAGE pay_calendar AS

    -- m_Pay_Calendar_Reset_Pay_Calendar: clear the current pay period marker.
    PROCEDURE reset_current(p_rows_updated OUT NUMBER);

    -- m_Pay_Calendar_Set_Pay_Calendar: mark one row current, either from the
    -- supplied parameters ($$PP_NUM / $$PP_END_YEAR) or from the system date.
    -- p_source returns 'PARAM' or 'SYSDATE' to describe which path was taken.
    PROCEDURE set_current(
        p_pp_num       IN  NUMBER DEFAULT NULL,
        p_pp_end_year  IN  NUMBER DEFAULT NULL,
        p_source       OUT VARCHAR2,
        p_rows_updated OUT NUMBER
    );

    -- m_Pay_Calendar_Verify_Pay_Calendar: exactly one row must be current.
    PROCEDURE verify_current;

    -- m_Pay_Calendar_Build_Message: the row the email is built from.
    PROCEDURE get_current(
        p_pp_num       OUT NUMBER,
        p_pp_end_year  OUT NUMBER,
        p_pp_start_dte OUT DATE,
        p_pp_end_dte   OUT DATE,
        p_pay_dte      OUT DATE
    );

END pay_calendar;
/

CREATE OR REPLACE PACKAGE BODY pay_calendar AS

    PROCEDURE reset_current(p_rows_updated OUT NUMBER) IS
    BEGIN
        UPDATE PAY_PERIOD
        SET    CURR_PP_FLAG = NULL
        WHERE  CURR_PP_FLAG = 'Y';

        p_rows_updated := SQL%ROWCOUNT;
    END reset_current;

    PROCEDURE set_current(
        p_pp_num       IN  NUMBER DEFAULT NULL,
        p_pp_end_year  IN  NUMBER DEFAULT NULL,
        p_source       OUT VARCHAR2,
        p_rows_updated OUT NUMBER
    ) IS
        l_param_match NUMBER := 0;
    BEGIN
        IF p_pp_num IS NOT NULL AND p_pp_end_year IS NOT NULL THEN
            SELECT COUNT(*)
            INTO   l_param_match
            FROM   PAY_PERIOD
            WHERE  PP_NUM = p_pp_num
            AND    PP_END_YEAR = p_pp_end_year;
        END IF;

        IF l_param_match > 0 THEN
            p_source := 'PARAM';

            UPDATE PAY_PERIOD
            SET    CURR_PP_FLAG = 'Y'
            WHERE  PP_NUM = p_pp_num
            AND    PP_END_YEAR = p_pp_end_year;
        ELSE
            p_source := 'SYSDATE';

            UPDATE PAY_PERIOD
            SET    CURR_PP_FLAG = 'Y'
            WHERE  PP_START_DTE <= TRUNC(SYSDATE)
            AND    PP_END_DTE >= TRUNC(SYSDATE);
        END IF;

        p_rows_updated := SQL%ROWCOUNT;
    END set_current;

    PROCEDURE verify_current IS
        l_count_current NUMBER;
    BEGIN
        SELECT COUNT(*)
        INTO   l_count_current
        FROM   PAY_PERIOD
        WHERE  CURR_PP_FLAG = 'Y';

        IF l_count_current = 0 THEN
            RAISE_APPLICATION_ERROR(-20001, 'There is no pay period set.');
        ELSIF l_count_current > 1 THEN
            RAISE_APPLICATION_ERROR(-20002, 'There are more than one pay periods set to current.');
        END IF;
    END verify_current;

    PROCEDURE get_current(
        p_pp_num       OUT NUMBER,
        p_pp_end_year  OUT NUMBER,
        p_pp_start_dte OUT DATE,
        p_pp_end_dte   OUT DATE,
        p_pay_dte      OUT DATE
    ) IS
    BEGIN
        SELECT PP_NUM, PP_END_YEAR, PP_START_DTE, PP_END_DTE, PAY_DTE
        INTO   p_pp_num, p_pp_end_year, p_pp_start_dte, p_pp_end_dte, p_pay_dte
        FROM   PAY_PERIOD
        WHERE  CURR_PP_FLAG = 'Y';
    END get_current;

END pay_calendar;
/
