set serveroutput on
whenever sqlerror exit sql.sqlcode rollback

declare
    l_tracking number;
    l_primary number;
    l_secondary number;
begin
    ehrp2biis_update.run_session(l_tracking, l_primary, l_secondary);
    if l_tracking <> 0 or l_primary <> 0 or l_secondary <> 0 then
        raise_application_error(-20100, 'Empty stage must write zero rows');
    end if;
    dbms_output.put_line('PASS: empty stage');
end;
/

insert all
    into ehrp.ps_gvt_job (emplid, empl_rcd, effdt, effseq, action_dt, gvt_wip_status,
        gvt_noa_code, he_noa_ext, std_hours, gvt_work_sched, he_al_balance, gvt_rtnd_step)
        values ('A', 0, date '2020-01-05', 0, date '2020-01-04', 'P', '948', '0', 20, 'I', 0, 0)
    into ehrp.ps_gvt_job (emplid, empl_rcd, effdt, effseq, action_dt, gvt_noa_code, std_hours)
        values ('A', 0, date '2020-01-06', 1, date '2020-01-03', '840', 40)
    into ehrp.ps_gvt_job (emplid, empl_rcd, effdt, effseq, gvt_noa_code, he_noa_ext)
        values ('B', 1, date '2021-03-10', 0, '948', '1')
    into ehrp.ps_gvt_job (emplid, empl_rcd, effdt, effseq, gvt_noa_code)
        values ('B', 1, date '2021-05-15', 0, '847')
    into ehrp.ps_gvt_job (emplid, empl_rcd, effdt, effseq)
        values ('B', 1, date '2022-01-01', 0)
select 1 from dual;

insert all
    into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq) values ('A', 0, date '2020-01-05', 0)
    into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq) values ('A', 0, date '2020-01-05', 0)
    into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq) values ('A', 0, date '2020-01-06', 1)
    into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq) values ('B', 1, date '2021-03-10', 0)
    into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq) values ('B', 1, date '2021-05-15', 0)
    into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq) values ('B', 1, date '2022-01-01', 1)
select 1 from dual;

insert into sequence_num_tbl (ehrp_year, ehrp_seq_number) values (2020, 1000);
insert into sequence_num_tbl (ehrp_year, ehrp_seq_number) values (2021, 2000);

insert all
    into ehrp.ps_gvt_awd_data (emplid, empl_rcd, effdt, effseq, goal_amt, earnings_end_dt)
        values ('A', 0, date '2020-01-05', 0, 110, date '2020-10-01')
    into ehrp.ps_gvt_awd_data (emplid, empl_rcd, effdt, effseq, goal_amt, gvt_tang_ben_amt, erncd)
        values ('A', 0, date '2020-01-06', 1, 120, 5, 'AWD')
    into ehrp.ps_gvt_awd_data (emplid, empl_rcd, effdt, effseq, goal_amt, earnings_end_dt)
        values ('B', 1, date '2021-03-10', 0, 130, date '2021-10-01')
    into ehrp.ps_gvt_awd_data (emplid, empl_rcd, effdt, effseq, oth_hrs)
        values ('B', 1, date '2021-05-15', 0, 7)
select 1 from dual;

insert all
    into ehrp.ps_gvt_ee_data_trk (emplid, empl_rcd, effdt, effseq, gvt_date_wrk, gvt_wip_status)
        values ('A', 0, date '2020-01-05', 0, date '2020-01-02', 'X')
    into ehrp.ps_gvt_ee_data_trk (emplid, empl_rcd, effdt, effseq, gvt_date_wrk, gvt_wip_status)
        values ('A', 0, date '2020-01-05', 0, date '2020-01-02', 'X')
select 1 from dual;

insert all
    into ehrp.ps_gvt_employment (emplid, empl_rcd, effdt, effseq, probation_dt,
        gvt_curr_apt_auth1, gvt_appt_limit_dys, gvt_spep, business_title)
        values ('A', 0, date '2020-01-05', 0, date '2020-02-29', ' ' || chr(9), 9, '07', 'Fixture Title')
    into ehrp.ps_gvt_employment (emplid, empl_rcd, effdt, effseq, probation_dt)
        values ('A', 0, date '2020-01-06', 1, date '2021-02-28')
    into ehrp.ps_gvt_pers_data (emplid, empl_rcd, effdt, effseq, first_name, city, state)
        values ('A', 0, date '2020-01-05', 0, 'Fixture', 'Town', 'MD')
    into ehrp.ps_gvt_pers_nid (emplid, empl_rcd, effdt, effseq, national_id)
        values ('A', 0, date '2020-01-05', 0, '000000001')
    into ehrp.ps_gvt_pers_nid (emplid, empl_rcd, effdt, effseq, national_id)
        values ('A', 0, date '2020-01-05', 0, '000000002')
    into ehrp.ps_he_fill_pos (emplid, empl_rcd, effdt, effseq, he_fill_position)
        values ('A', 0, date '2020-01-05', 0, 'Y')
    into ehrp.ps_gvt_citizenship (emplid, empl_rcd, effdt, effseq, citizenship_status)
        values ('A', 0, date '2020-01-05', 0, '2')
    into ehrp.ps_jpm_jp_items (jpm_profile_id, jpm_cat_type, eff_status, jpm_cat_item_id, jpm_integer_2, major_code)
        values ('A', 'DEG', 'A', '03', 2012, '012345')
    into ehrp.ps_jpm_jp_items (jpm_profile_id, jpm_cat_type, eff_status, jpm_cat_item_id, jpm_integer_2)
        values ('A', 'DEG', 'I', '04', 2013)
    into ehrp.ps_jpm_jp_items (jpm_profile_id, jpm_cat_type, eff_status, jpm_cat_item_id, jpm_integer_2)
        values ('B', 'NONDEG', 'A', '05', 2014)
select 1 from dual;

commit;

declare
    l_tracking number;
    l_primary number;
    l_secondary number;
    l_count number;
    procedure assert_count(actual number, expected number, label varchar2) is
    begin
        if actual is null or actual <> expected then
            raise_application_error(-20101, label || ': expected ' || expected || ', got ' || actual);
        end if;
    end;
begin
    ehrp2biis_update.run_session(l_tracking, l_primary, l_secondary);
    assert_count(l_tracking, 5, 'tracking');
    assert_count(l_primary, 5, 'primary');
    assert_count(l_secondary, 5, 'secondary');
    select count(*) into l_count
    from ehrp_recs_tracking_tbl t
    join nwk_action_primary_tbl p on p.event_id = t.biis_event_id
    join nwk_action_secondary_tbl s on s.event_id = t.biis_event_id
    where t.biis_event_id in (1001, 1002, 1003, 2001, 2002)
      and t.effdt = p.event_eff_dte
      and t.load_date = p.load_date
      and p.load_date = trunc(sysdate)
      and p.as_of_day = to_char(p.load_date, 'MM/DD/YYYY')
      and p.load_id = 'NK' || to_char(p.load_date, 'YYYYMMDD');
    assert_count(l_count, 5, 'shared event IDs, year seeds, and load fields');
    select count(*) into l_count
    from ehrp_recs_tracking_tbl t
    join nwk_action_primary_tbl p on p.event_id = t.biis_event_id
    join nwk_action_secondary_tbl s on s.event_id = t.biis_event_id
    where t.biis_event_id in (1001, 1002)
      and t.effdt = date '2020-01-05'
      and t.event_submitted_dt = date '2020-01-02'
      and p.event_submitted_dte = t.event_submitted_dt
      and p.ann_lv_cur_bal_hrs is null
      and p.curr_appt_auth1_cd is null
      and p.appt_lmt_nte_90day_cd = '9'
      and p.special_program_cd = 7
      and p.prob_trial_period_start_dte = date '2019-02-28'
      and p.emp_first_name = 'Fixture'
      and p.emp_resid_city_st_name = 'Town,  MD'
      and p.position_title_name = 'FIXTURE TITLE'
      and p.filling_position_cd = 'Y'
      and p.ssn in ('000000001', '000000002')
      and p.us_citizenship_cd = '1'
      and p.education_level_cd = '03'
      and p.year_degree_attained_dte = 2012
      and p.base_hrs = 20
      and s.recruitment_bonus_amt = 110
      and s.recruitment_exp_dte = date '2020-10-01'
      and s.relocation_bonus_amt is null
      and s.retnd1_step_cd = '0.0000000000000';
    assert_count(l_count, 2, 'duplicate staged rows and connected lookup transformations');
    select count(*) into l_count
    from nwk_action_primary_tbl
    where event_id = 1003 and effseq = 1 and event_submitted_dte = date '2020-01-03'
      and prob_trial_period_start_dte = date '2020-02-28'
      and cash_award_amt = 120 and cash_award_bnft_amt = 5 and base_hrs = 80;
    assert_count(l_count, 1, 'cash award, fallback date, and non-leap probation date');
    select count(*) into l_count
    from nwk_action_secondary_tbl s join nwk_action_primary_tbl p on p.event_id = s.event_id
    where s.event_id = 2001 and s.relocation_exp_dte = date '2021-10-01'
      and s.relocation_bonus_amt is null and s.recruitment_bonus_amt is null
      and p.us_citizenship_cd = '8' and p.education_level_cd is null;
    assert_count(l_count, 1, '948/1 expiry does not imply a relocation amount');
    select count(*) into l_count from nwk_action_secondary_tbl
    where event_id = 2002 and time_off_award_amt = 7 and time_off_granted_hrs = 7;
    assert_count(l_count, 1, 'time-off award');
    dbms_output.put_line('PASS: five rows per target; keys, lookups, transforms, and load formats');

    rollback;
    select count(*) into l_count from ehrp_recs_tracking_tbl;
    assert_count(l_count, 0, 'caller rollback tracking');
    select count(*) into l_count from nwk_action_primary_tbl;
    assert_count(l_count, 0, 'caller rollback primary');
    select count(*) into l_count from nwk_action_secondary_tbl;
    assert_count(l_count, 0, 'caller rollback secondary');
    dbms_output.put_line('PASS: caller controls transaction');

    insert into nwk_new_ehrp_actions_tbl (emplid, empl_rcd, effdt, effseq)
    values ('B', 1, date '2022-01-01', 0);
    begin
        ehrp2biis_update.run_session(l_tracking, l_primary, l_secondary);
        raise_application_error(-20102, 'Missing sequence seed must fail');
    exception
        when others then
            if sqlcode <> -1400 then
                raise;
            end if;
    end;
    select count(*) into l_count from ehrp_recs_tracking_tbl;
    assert_count(l_count, 0, 'failed insert tracking');
    select count(*) into l_count from nwk_action_primary_tbl;
    assert_count(l_count, 0, 'failed insert primary');
    select count(*) into l_count from nwk_action_secondary_tbl;
    assert_count(l_count, 0, 'failed insert secondary');
    dbms_output.put_line('PASS: missing sequence seed fails without partial writes');
    rollback;
end;
/
exit success rollback
