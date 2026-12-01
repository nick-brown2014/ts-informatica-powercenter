WHENEVER SQLERROR EXIT SQL.SQLCODE

CREATE GLOBAL TEMPORARY TABLE comptime_feed_stage (
    field_count           NUMBER NOT NULL,
    ssn                   VARCHAR2(4000 BYTE),
    name                  VARCHAR2(4000 BYTE),
    current_acct          VARCHAR2(4000 BYTE),
    current_org           VARCHAR2(4000 BYTE),
    flsa_status           VARCHAR2(4000 BYTE),
    comp_time_cur_bal     VARCHAR2(4000 BYTE),
    comp_time_year_earned VARCHAR2(4000 BYTE),
    pp_end_date           VARCHAR2(4000 BYTE),
    daily_date_earned     VARCHAR2(4000 BYTE),
    comp_time_rate        VARCHAR2(4000 BYTE),
    comp_time_hours       VARCHAR2(4000 BYTE),
    comp_time_undef       VARCHAR2(4000 BYTE)
) ON COMMIT DELETE ROWS;
