-- Step 4: mirrors session s_Pay_Calendar_Build_Message / mapping m_Pay_Calendar_Build_Message,
-- SQ_PAY_PERIOD source filter PAY_PERIOD.CURR_PP_FLAG = 'Y'. Row feeds exp_Initial which builds
-- $$MAP_SUBJECT and $$MAP_MESSAGE.
SELECT PP_NUM, PP_END_YEAR, PP_START_DTE, PP_END_DTE
  FROM PAY_PERIOD
 WHERE CURR_PP_FLAG = 'Y'
