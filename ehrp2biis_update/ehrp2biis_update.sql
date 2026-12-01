whenever sqlerror exit sql.sqlcode

create or replace package ehrp2biis_update authid definer as
    procedure run_session(
        o_tracking_rows out number,
        o_primary_rows out number,
        o_secondary_rows out number
    );
end ehrp2biis_update;
/
show errors package ehrp2biis_update

create or replace package body ehrp2biis_update as
    -- m_EHRP2BIIS_UPDATE (XML/EHRP2BIIS_UPDATE:745-2562).
    procedure run_session(
        o_tracking_rows out number,
        o_primary_rows out number,
        o_secondary_rows out number
    ) is
        l_load_date constant date := trunc(sysdate);
        -- IS_SPACES also recognizes tab, LF, vertical tab, formfeed and CR.
        l_space_chars constant varchar2(7) := 'x ' || chr(9) || chr(10) || chr(11) || chr(12) || chr(13);
    begin
        -- All three targets share load order 1 (2558-2560). No router or update strategy.
        insert all
            into nknight.ehrp_recs_tracking_tbl (
                emplid, empl_rcd, effdt, effseq, event_submitted_dt, gvt_wip_status,
                noa_cd, noa_suffix_cd, biis_event_id, load_date
            ) values (
                emplid, empl_rcd, effdt, effseq, o_event_submitted_dte, gvt_wip_status,
                gvt_noa_code, he_noa_ext, o_event_id, o_load_date
            )
            into nknight.nwk_action_primary_tbl (
                event_id, agcy_assign_cd, agcy_subelement_cd, agcy_subelement_prior_cd,
                ann_lv_crdt_reductn_hrs, ann_lv_cur_bal_hrs, ann_lv_lump_sum_paid_hrs,
                ann_lv_prior_year_bal_hrs, ann_lv_restored_bal_lv_hrs,
                ann_lv_restored_bal1_hrs, ann_lv_restored_bal2_hrs, ann_lv_ytd_used_hrs,
                ann_salary_rate_amt, annuitant_ind_cd, appt_lmt_nte_90day_cd,
                appt_lmt_nte_hrs, appt_nte_dte, appt_type_cd, awop_wgi_start_dte,
                awop_ytd_hrs, bargaining_unit_cd, base_hrs, birth_dte, can_cd,
                career_start_dte, cash_award_amt, cash_award_bnft_amt,
                competitive_level_cd, crdtbl_mil_srvc_period, duty_station_cd,
                education_level_cd, emp_eod_dte, emp_first_name, emp_grade_start_dte,
                emp_last_name, emp_mid_init, emp_resid_city_st_name,
                emp_resid_geogphcl_loc_cd, emp_resid_postal_cd, emp_resid_street_name,
                event_eff_dte, event_submitted_dte, fegli_cd, fegli_living_bnft_cd,
                fegli_living_bnft_remain_amt, fers_cov_cd, filling_position_cd,
                flsa_catgry_cd, frozen_service_period, grade_cd, handicap_cd,
                hrly_rate_amt, instructional_program_cd, legal_auth_cd, legal_auth_txt,
                legal_auth2_cd, legal_auth2_txt, locality_pay_amt, lv_scd_dte,
                lwop_awop_wgi_hrs, noa_cd, noa_suffix_cd, orgtnl_component_cd,
                pay_basis_cd, pay_plan_cd, permanent_temp_position_cd,
                personnel_office_id_cd, position_change_end_dte, position_num,
                position_occupied_cd, position_title_name, prd_cd, prev_retmt_cov_cd,
                prob_trial_period_start_dte, race_natl_origin_cd,
                reemp_annuitant_hrly_rate_amt, reemp_annuitant_monthly_amt,
                retmt_plan_cd, schld_ann_salary_amt, schld_hrly_rate_amt,
                severance_pay_amt, severance_pay_start_dte, severance_pay_tot_amt,
                sex_cd, sick_lv_crdt_reductn_hrs, sick_lv_cur_bal_hrs,
                sick_lv_fers_elect_bal_hrs, sick_lv_prior_year_bal_hrs,
                sick_lv_ytd_accrd_hrs, sick_lv_ytd_used_hrs, special_program_cd, ssn,
                step_cd, supervsry_mgrl_prob_start_dte, suspension_end_dte,
                temp_promtn_exp_dte, tenure_cd, union_cd, us_citizenship_cd,
                veterans_preference_cd, veterans_status_cd, wgi_start_dte,
                wgi_status_cd, work_schedule_cd, year_degree_attained_dte, as_of_day,
                load_id, emp_id, load_date, effseq, empl_rec_no, ehrp_type_action,
                ehrp_action_reason, gvt_wip_status, gvt_status_type,
                ehrp_position_number, setid, curr_appt_auth1_cd, curr_appt_auth2_cd,
                leo_position_cd, temp_gvt_effdt, reports_to, position_entry_dt,
                wgi_due_dt
            ) values (
                o_event_id, o_agcy_assign_cd, gvt_xfer_to_agcy,
                o_agcy_subelement_prior_cd, o_he_al_red_cred, o_he_al_balance,
                o_he_lump_hrs, o_he_al_carryover, o_he_res_balance, o_he_res_lastyr,
                o_he_res_twoyrs, o_he_al_total, annl_benef_base_rt, gvt_ann_ind,
                to_char(emp_gvt_appt_limit_dys, 'TM9'), o_appt_limit_nte_hrs,
                emp_gvt_appt_expir_dt, gvt_type_of_appt, emp_last_increase_dt,
                o_he_awop_sep, barg_unit, o_base_hours, pers_birthdate, acct_cd,
                emp_gvt_cnv_begin_date, o_cash_award_amt, o_cash_award_bnft_amt,
                emp_gvt_comp_lvl_perm, pers_gvt_cred_mil_svce, location,
                edu_jpm_cat_item_id, emp_hire_dt, pers_first_name, grade_entry_dt,
                pers_last_name, pers_middle_name, o_emp_resid_city_state_name,
                pers_geo_code, pers_postal, pers_address1, effdt, o_event_submitted_dte,
                gvt_fegli, gvt_fegli_living, gvt_living_amt, gvt_fers_coverage,
                fill_he_fill_position, flsa_status, gvt_csrs_frozn_svc, grade,
                pers_gvt_disability_cd, hourly_rt, edu_major_code, gvt_leg_auth_1,
                o_leg_auth_txt_1, gvt_leg_auth_2, o_leg_auth_txt_2, gvt_locality_adj,
                emp_service_dt, o_he_awop_wigi, gvt_noa_code, he_noa_ext, deptid,
                gvt_pay_basis, gvt_pay_plan, o_perm_temp_position_cd, gvt_poi,
                emp_gvt_temp_psn_expir, jobcode, gvt_posn_occupied, o_business_title,
                gvt_pay_rate_deter, gvt_prev_ret_covrg, o_probation_dt,
                pers_ethnic_group, o_gvt_annuity_offset, o_gvt_annuity_offset,
                gvt_retire_plan, gvt_comprate, gvt_hrly_rt_no_loc, o_severance_pay_amt,
                o_severance_pay_start_dte, o_severance_total_amt, pers_sex,
                o_he_sl_red_cred, o_he_sl_balance, o_he_frozen_sl, o_he_sl_carryover,
                o_he_sl_accrual, o_he_sl_total, to_number(emp_gvt_spep),
                nid_national_id, gvt_step, emp_gvt_supv_prob_dt, emp_gvt_detail_expires,
                emp_gvt_temp_pro_expir, emp_gvt_tenure, o_union_cd,
                o_citizenship_status, pers_gvt_vet_pref_appt, pers_military_status,
                step_entry_dt, emp_gvt_wgi_status, gvt_work_sched, year_degree,
                to_char(o_load_date, 'MM/DD/YYYY'), o_load_id, emplid, o_load_date,
                o_effseq, empl_rcd, action, action_reason, gvt_wip_status,
                gvt_status_type, position_nbr, setid_dept, o_gvt_curr_apt_auth1,
                o_gvt_curr_apt_auth2, gvt_leo_position, gvt_effdt, reports_to,
                position_entry_dt, emp_gvt_wgi_due_date
            )
            into nknight.nwk_action_secondary_tbl (
                event_id, buyout_amt, buyout_eff_dte, mil_lv_cur_fy_hrs,
                mil_lv_emerg_cur_fy_hrs, mil_srvc_branch_cd,
                mil_srvc_branch_component_cd, pay_table_num, recruitment_bonus_amt,
                recruitment_exp_dte, relocation_bonus_amt, relocation_exp_dte,
                retmt_scd_dte, retnd1_eff_dte, retnd1_exp_dte, retnd1_grade_cd,
                retnd1_pay_plan_cd, retnd1_step_cd, rif_scd_dte, time_off_award_amt,
                time_off_granted_hrs, tsp_emp_pp_und_ded_amt,
                tsp_emp_pp_und_ded_pymt_count, tsp_emp_prev_govt_contb_amt,
                tsp_emp_und_ded_outstndg_amt, tsp_govt_und_ded_outstndg_amt,
                tsp_scd_dte, tsp_und_ded_ltr_num, tsp_und_ded_option_cd,
                tsp_und_ded_stop_option_cd, tsp_vesting_cd, lwop_start_dte, leo_scd_dt,
                paygroup
            ) values (
                o_event_id, o_buyout_amt, buyout_effdt, he_reg_military,
                he_spc_military, pers_gvt_military_comp, pers_gvt_military_comp,
                sal_admin_plan, o_recruitment_bonus_amt, o_recruitment_exp_dte,
                o_relocation_bonus_amt, o_relocation_exp_dte, emp_gvt_scd_retire,
                emp_gvt_rtnd_grade_beg, emp_gvt_rtnd_grade_exp, gvt_rtnd_grade,
                gvt_rtnd_pay_plan, retnd1_step_text, emp_cmpny_seniority_dt,
                o_time_off_award_amt, o_time_off_granted_hrs, he_pp_uded_amt,
                he_no_tsp_payper, he_tspa_sub_yr, he_emp_uded_amt, he_gvt_uded_amt,
                emp_gvt_scd_tsp, he_tltr_no, he_uded_pay_cd, he_tsp_canc_cd,
                o_tsp_vesting_cd, lwop_start_date, emp_gvt_scd_leo, paygroup
            )
        with source_rows as (
            -- SQ_PS_GVT_JOB override (1040): keep every staged key match, including duplicates.
            select
                j.emplid, j.empl_rcd, j.effdt, j.effseq, j.deptid, j.jobcode,
                j.position_nbr, j.action, j.action_dt, j.action_reason, j.location,
                j.position_entry_dt, j.reg_temp, j.company, j.paygroup, j.std_hours,
                j.std_hrs_frequency, j.sal_admin_plan, j.grade, j.grade_entry_dt,
                j.step_entry_dt, j.acct_cd, j.comprate, j.hourly_rt,
                j.annl_benef_base_rt, j.setid_dept, j.flsa_status, j.gvt_effdt,
                j.gvt_wip_status, j.gvt_status_type, j.gvt_noa_code, j.gvt_leg_auth_1,
                j.gvt_par_auth_d1, j.gvt_par_auth_d1_2, j.gvt_leg_auth_2,
                j.gvt_par_auth_d2, j.gvt_par_auth_d2_2, j.gvt_par_nte_date,
                j.gvt_work_sched, j.gvt_sub_agency, j.gvt_pay_rate_deter, j.gvt_step,
                j.gvt_rtnd_pay_plan, j.gvt_rtnd_grade, j.gvt_rtnd_step, j.gvt_pay_basis,
                j.gvt_comprate, j.gvt_locality_adj, j.gvt_hrly_rt_no_loc,
                j.gvt_xfer_from_agcy, j.gvt_xfer_to_agcy, j.gvt_retire_plan,
                j.gvt_ann_ind, j.gvt_fegli, j.gvt_fegli_living, j.gvt_living_amt,
                j.gvt_annuity_offset, j.gvt_csrs_frozn_svc, j.gvt_prev_ret_covrg,
                j.gvt_fers_coverage, j.gvt_type_of_appt, j.gvt_poi, j.gvt_posn_occupied,
                j.gvt_leo_position, j.gvt_pay_plan, j.union_cd, j.barg_unit,
                j.reports_to, j.he_noa_ext, j.he_al_carryover, j.he_al_accrual,
                j.he_al_red_cred, j.he_al_total, j.he_al_balance, j.he_sl_carryover,
                j.he_sl_accrual, j.he_sl_red_cred, j.he_sl_total, j.he_sl_balance,
                j.he_res_lastyr, j.he_res_twoyrs, j.he_res_threeyrs, j.he_res_balance,
                j.he_lump_hrs, j.he_awop_sep, j.he_awop_wigi, j.he_reg_military,
                j.he_spc_military, j.he_frozen_sl, j.he_tspa_sub_yr, j.he_tltr_no,
                j.he_uded_pay_cd, j.he_tsp_canc_cd, j.he_pp_uded_amt, j.he_emp_uded_amt,
                j.he_gvt_uded_amt, j.he_no_tsp_payper,
                extract(year from j.effdt) as effective_year
            from ehrp.ps_gvt_job j
            join nknight.nwk_new_ehrp_actions_tbl n
              on n.emplid = j.emplid
             and n.empl_rcd = j.empl_rcd
             and n.effdt = j.effdt
             and n.effseq = j.effseq
        ), tracker_override as (
            -- lkp_PS_GVT_EE_DATA_TRK override (1490). Status is projected, not a key.
            select distinct a.gvt_date_wrk, a.emplid, a.empl_rcd, a.effdt, a.effseq,
                            a.gvt_wip_status
            from ehrp.ps_gvt_ee_data_trk a
        ), person_override as (
            -- lkp_PS_GVT_PERS_DATA override (1737).
            select
                p.birthdate, p.first_name, p.last_name, p.middle_name, p.state,
                p.postal, p.address1, p.gvt_disability_cd, p.ethnic_group,
                p.gvt_vet_pref_appt, p.military_status, p.gvt_mil_resrve_cat,
                p.geo_code, p.sex, p.gvt_military_comp, p.gvt_cred_mil_svce, p.city,
                p.emplid, p.empl_rcd, p.effdt, p.effseq
            from ehrp.ps_gvt_pers_data p
            join nknight.nwk_new_ehrp_actions_tbl n
              on p.emplid = n.emplid
             and p.empl_rcd = n.empl_rcd
             and p.effdt = n.effdt
             and p.effseq = n.effseq
        ), degree_override as (
            -- lkp_PS_JPM_JP_ITEMS override (1915); only connected outputs needed.
            select jpm_profile_id, major_code, jpm_cat_item_id, jpm_integer_2
            from ehrp.ps_jpm_jp_items
            where jpm_cat_type = 'DEG' and eff_status = 'A'
        ), seq_lookup as (
            -- lkp_OLD_SEQUENCE_NUMBER (lines 760-761): Use Any Value.
            select
                ehrp_year, ehrp_seq_number,
                row_number() over (partition by ehrp_year order by ehrp_year) as lookup_row
            from nknight.sequence_num_tbl
        ), emp_lookup as (
            -- lkp_PS_GVT_EMPLOYMENT (lines 1142-1143): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, gvt_cnv_begin_date, gvt_temp_psn_expir,
                gvt_appt_limit_dys, hire_dt, gvt_spep, gvt_supv_prob_dt,
                gvt_appt_expir_dt, last_increase_dt, gvt_comp_lvl_perm,
                gvt_detail_expires, gvt_temp_pro_expir, gvt_tenure, gvt_wgi_status,
                service_dt, gvt_scd_retire, gvt_scd_tsp, gvt_rtnd_grade_beg,
                gvt_rtnd_grade_exp, gvt_sabbatic_expir, gvt_curr_apt_auth1,
                gvt_curr_apt_auth2, cmpny_seniority_dt, business_title,
                gvt_appt_limit_hrs, probation_dt, gvt_scd_leo, gvt_wgi_due_date,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from ehrp.ps_gvt_employment
        ), nid_lookup as (
            -- lkp_PS_GVT_PERS_NID (lines 1189-1190): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, national_id,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from ehrp.ps_gvt_pers_nid
        ), awd_lookup as (
            -- lkp_PS_GVT_AWD_DATA (lines 1442-1443): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, goal_amt, oth_hrs, earnings_end_dt,
                erncd, gvt_tang_ben_amt, oth_pay,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from ehrp.ps_gvt_awd_data
        ), trk_lookup as (
            -- lkp_PS_GVT_EE_DATA_TRK (lines 1494-1495): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, gvt_date_wrk,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from tracker_override
        ), fill_lookup as (
            -- lkp_PS_HE_FILL_POS (lines 1537-1538): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, he_fill_position,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from ehrp.ps_he_fill_pos
        ), ctz_lookup as (
            -- lkp_PS_GVT_CITIZENSHIP (lines 1582-1583): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, citizenship_status,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from ehrp.ps_gvt_citizenship
        ), pers_lookup as (
            -- lkp_PS_GVT_PERS_DATA (lines 1741-1742): Use Any Value.
            select
                emplid, empl_rcd, effdt, effseq, birthdate, first_name, last_name,
                middle_name, state, postal, address1, gvt_disability_cd, ethnic_group,
                gvt_vet_pref_appt, military_status, gvt_mil_resrve_cat, geo_code, sex,
                gvt_military_comp, gvt_cred_mil_svce, city,
                row_number() over (partition by emplid, empl_rcd, effdt, effseq order by emplid, empl_rcd, effdt, effseq) as lookup_row
            from person_override
        ), edu_lookup as (
            -- lkp_PS_JPM_JP_ITEMS (lines 1919-1920): Use Any Value.
            select
                jpm_profile_id, major_code, jpm_cat_item_id, jpm_integer_2,
                row_number() over (partition by jpm_profile_id order by jpm_profile_id) as lookup_row
            from degree_override
        ), joined_rows as (
            select j.*,
                seq.ehrp_seq_number as seq_ehrp_seq_number, emp.gvt_cnv_begin_date as
                emp_gvt_cnv_begin_date, emp.gvt_temp_psn_expir as
                emp_gvt_temp_psn_expir, emp.gvt_appt_limit_dys as
                emp_gvt_appt_limit_dys, emp.hire_dt as emp_hire_dt, emp.gvt_spep as
                emp_gvt_spep, emp.gvt_supv_prob_dt as emp_gvt_supv_prob_dt,
                emp.gvt_appt_expir_dt as emp_gvt_appt_expir_dt, emp.last_increase_dt as
                emp_last_increase_dt, emp.gvt_comp_lvl_perm as emp_gvt_comp_lvl_perm,
                emp.gvt_detail_expires as emp_gvt_detail_expires, emp.gvt_temp_pro_expir
                as emp_gvt_temp_pro_expir, emp.gvt_tenure as emp_gvt_tenure,
                emp.gvt_wgi_status as emp_gvt_wgi_status, emp.service_dt as
                emp_service_dt, emp.gvt_scd_retire as emp_gvt_scd_retire,
                emp.gvt_scd_tsp as emp_gvt_scd_tsp, emp.gvt_rtnd_grade_beg as
                emp_gvt_rtnd_grade_beg, emp.gvt_rtnd_grade_exp as
                emp_gvt_rtnd_grade_exp, emp.gvt_sabbatic_expir as
                emp_gvt_sabbatic_expir, emp.gvt_curr_apt_auth1 as
                emp_gvt_curr_apt_auth1, emp.gvt_curr_apt_auth2 as
                emp_gvt_curr_apt_auth2, emp.cmpny_seniority_dt as
                emp_cmpny_seniority_dt, emp.business_title as emp_business_title,
                emp.gvt_appt_limit_hrs as emp_gvt_appt_limit_hrs, emp.probation_dt as
                emp_probation_dt, emp.gvt_scd_leo as emp_gvt_scd_leo,
                emp.gvt_wgi_due_date as emp_gvt_wgi_due_date, nid.national_id as
                nid_national_id, awd.goal_amt as awd_goal_amt, awd.oth_hrs as
                awd_oth_hrs, awd.earnings_end_dt as awd_earnings_end_dt, awd.erncd as
                awd_erncd, awd.gvt_tang_ben_amt as awd_gvt_tang_ben_amt, awd.oth_pay as
                awd_oth_pay, trk.gvt_date_wrk as trk_gvt_date_wrk, fill.he_fill_position
                as fill_he_fill_position, ctz.citizenship_status as
                ctz_citizenship_status, pers.birthdate as pers_birthdate,
                pers.first_name as pers_first_name, pers.last_name as pers_last_name,
                pers.middle_name as pers_middle_name, pers.state as pers_state,
                pers.postal as pers_postal, pers.address1 as pers_address1,
                pers.gvt_disability_cd as pers_gvt_disability_cd, pers.ethnic_group as
                pers_ethnic_group, pers.gvt_vet_pref_appt as pers_gvt_vet_pref_appt,
                pers.military_status as pers_military_status, pers.gvt_mil_resrve_cat as
                pers_gvt_mil_resrve_cat, pers.geo_code as pers_geo_code, pers.sex as
                pers_sex, pers.gvt_military_comp as pers_gvt_military_comp,
                pers.gvt_cred_mil_svce as pers_gvt_cred_mil_svce, pers.city as
                pers_city, edu.major_code as edu_major_code, edu.jpm_cat_item_id as
                edu_jpm_cat_item_id, edu.jpm_integer_2 as edu_jpm_integer_2
            from source_rows j
            left join seq_lookup seq
              on seq.ehrp_year = j.effective_year
             and seq.lookup_row = 1
            left join emp_lookup emp
              on emp.emplid = j.emplid
             and emp.empl_rcd = j.empl_rcd
             and emp.effdt = j.effdt
             and emp.effseq = j.effseq
             and emp.lookup_row = 1
            left join nid_lookup nid
              on nid.emplid = j.emplid
             and nid.empl_rcd = j.empl_rcd
             and nid.effdt = j.effdt
             and nid.effseq = j.effseq
             and nid.lookup_row = 1
            left join awd_lookup awd
              on awd.emplid = j.emplid
             and awd.empl_rcd = j.empl_rcd
             and awd.effdt = j.effdt
             and awd.effseq = j.effseq
             and awd.lookup_row = 1
            left join trk_lookup trk
              on trk.emplid = j.emplid
             and trk.empl_rcd = j.empl_rcd
             and trk.effdt = j.effdt
             and trk.effseq = j.effseq
             and trk.lookup_row = 1
            left join fill_lookup fill
              on fill.emplid = j.emplid
             and fill.empl_rcd = j.empl_rcd
             and fill.effdt = j.effdt
             and fill.effseq = j.effseq
             and fill.lookup_row = 1
            left join ctz_lookup ctz
              on ctz.emplid = j.emplid
             and ctz.empl_rcd = j.empl_rcd
             and ctz.effdt = j.effdt
             and ctz.effseq = j.effseq
             and ctz.lookup_row = 1
            left join pers_lookup pers
              on pers.emplid = j.emplid
             and pers.empl_rcd = j.empl_rcd
             and pers.effdt = j.effdt
             and pers.effseq = j.effseq
             and pers.lookup_row = 1
            left join edu_lookup edu
              on edu.jpm_profile_id = j.emplid
             and edu.lookup_row = 1
        )
        -- exp_MAIN2BIIS (1218-1406). EFFDT sort makes each effective year contiguous;
        -- apply that year's seed once and increment for each joined source row.
        -- exp_PERS_DATA (1770-1789) only passes lookup outputs through.
        select joined_rows.*,
               seq_ehrp_seq_number + row_number() over (
                   partition by effective_year order by effdt
               ) as o_event_id,
               company || gvt_sub_agency as o_agcy_assign_cd,
               case when translate(gvt_xfer_from_agcy, l_space_chars, 'x') is not null
                    then gvt_xfer_from_agcy || '00' end as o_agcy_subelement_prior_cd,
               case when he_al_red_cred = 0 then null else he_al_red_cred end as o_he_al_red_cred,
               case when he_al_balance = 0 then null else he_al_balance end as o_he_al_balance,
               case when he_lump_hrs = 0 then null else he_lump_hrs end as o_he_lump_hrs,
               case when he_al_carryover = 0 then null else he_al_carryover end as o_he_al_carryover,
               case when he_res_lastyr = 0 then null else he_res_lastyr end as o_he_res_lastyr,
               case when he_res_balance = 0 then null else he_res_balance end as o_he_res_balance,
               case when he_res_twoyrs = 0 then null else he_res_twoyrs end as o_he_res_twoyrs,
               case when he_al_total = 0 then null else he_al_total end as o_he_al_total,
               case when he_awop_sep = 0 then null else he_awop_sep end as o_he_awop_sep,
               case when gvt_work_sched = 'I' then std_hours else std_hours*2 end as o_base_hours,
               upper(gvt_par_auth_d1 || rtrim(gvt_par_auth_d1_2)) as o_leg_auth_txt_1,
               upper(gvt_par_auth_d2 || rtrim(gvt_par_auth_d2_2)) as o_leg_auth_txt_2,
               case when he_awop_wigi = 0 then null else he_awop_wigi end as o_he_awop_wigi,
               case when std_hours < 40 then 3 when std_hours >= 40 then 1
                    else 0 end as o_perm_temp_position_cd,
               case when gvt_annuity_offset = 0 then null else gvt_annuity_offset end as o_gvt_annuity_offset,
               case when he_sl_red_cred = 0 then null else he_sl_red_cred end as o_he_sl_red_cred,
               case when he_sl_balance = 0 then null else he_sl_balance end as o_he_sl_balance,
               case when he_frozen_sl = 0 then null else he_frozen_sl end as o_he_frozen_sl,
               case when he_sl_carryover = 0 then null else he_sl_carryover end as o_he_sl_carryover,
               case when he_sl_accrual = 0 then null else he_sl_accrual end as o_he_sl_accrual,
               case when he_sl_total = 0 then null else he_sl_total end as o_he_sl_total,
               case when translate(union_cd, l_space_chars, 'x') is not null
                    then union_cd end as o_union_cd,
               pers_city || ',  ' || pers_state as o_emp_resid_city_state_name,
               effseq as o_effseq,
               'NK' || to_char(l_load_date, 'YYYYMMDD') as o_load_id,
               l_load_date as o_load_date,
               case when gvt_noa_code in ('840', '841', '842', '843', '844', '845', '848',
                   '849', '873', '874', '875', '876', '877', '878', '879') and not
                   (awd_erncd in ('RCR', 'RLC')) then awd_goal_amt when gvt_noa_code in
                   ('817', '889') then awd_goal_amt end as o_cash_award_amt,
               case when gvt_noa_code in ('840', '841', '842', '843', '844', '845', '848',
                   '849', '873', '874', '875', '876', '877', '878', '879') and not
                   (awd_erncd in ('RCR', 'RLC')) then awd_gvt_tang_ben_amt end as o_cash_award_bnft_amt,
               case when gvt_noa_code = '815' or (gvt_noa_code = '948' and he_noa_ext = '0')
                   then awd_goal_amt end as o_recruitment_bonus_amt,
               case when gvt_noa_code in ('816') then awd_goal_amt end as o_relocation_bonus_amt,
               case when gvt_noa_code in ('846', '847') then awd_oth_hrs end as o_time_off_award_amt,
               case when gvt_noa_code in ('846', '847') then awd_oth_hrs end as o_time_off_granted_hrs,
               case when ctz_citizenship_status = '1' or ctz_citizenship_status = '2' then
                   '1' else '8' end as o_citizenship_status,
               case when gvt_retire_plan in ('K', 'M') then case when gvt_type_of_appt in
                   ('55', '34', '36', '46', '44') then 2 else 3 end else 0 end as o_tsp_vesting_cd,
               case when trk_gvt_date_wrk is null then action_dt else trk_gvt_date_wrk end as o_event_submitted_dte,
               case when gvt_noa_code = '815' or (gvt_noa_code = '948' and he_noa_ext = '0')
                   then awd_earnings_end_dt end as o_recruitment_exp_dte,
               case when gvt_noa_code = '816' or (gvt_noa_code = '948' and he_noa_ext = '1')
                   then awd_earnings_end_dt end as o_relocation_exp_dte,
               case when translate(emp_gvt_curr_apt_auth1, l_space_chars, 'x') is not null
                    then emp_gvt_curr_apt_auth1 end as o_gvt_curr_apt_auth1,
               case when translate(emp_gvt_curr_apt_auth2, l_space_chars, 'x') is not null
                    then emp_gvt_curr_apt_auth2 end as o_gvt_curr_apt_auth2,
               case when gvt_noa_code in ('460', '473') then effdt end as lwop_start_date,
               case when gvt_noa_code = '825' then effdt end as buyout_effdt,
               upper(emp_business_title) as o_business_title,
               case when gvt_noa_code = '825' and action = 'BON' then awd_goal_amt end as o_buyout_amt,
               case when emp_gvt_appt_limit_hrs = 0 then null else emp_gvt_appt_limit_hrs end as o_appt_limit_nte_hrs,
               case when edu_jpm_integer_2 = 0 then null else edu_jpm_integer_2 end as year_degree,
               case when gvt_noa_code in ('304', '312', '356', '357') then awd_oth_pay end as o_severance_pay_amt,
               case when gvt_noa_code in ('304', '312', '356', '357') then awd_goal_amt end as o_severance_total_amt,
               case when gvt_noa_code in ('304', '312', '356', '357') then effdt end as o_severance_pay_start_dte,
               case when extract(month from emp_probation_dt) = 2
                         and extract(day from emp_probation_dt) = 29
                     then cast((emp_probation_dt - 1) - interval '1' year as date)
                     else cast(emp_probation_dt - interval '1' year as date) end as o_probation_dt,
               -- The afterload script recognizes this exact string as the zero sentinel.
               case when gvt_rtnd_step = 0 then '0.0000000000000'
                    else to_char(gvt_rtnd_step, 'TM9')
               end as retnd1_step_text
        from joined_rows;

        -- Unconditional INSERT ALL writes exactly one row per target per source row.
        o_tracking_rows := sql%rowcount / 3;
        o_primary_rows := o_tracking_rows;
        o_secondary_rows := o_tracking_rows;
    end run_session;
end ehrp2biis_update;
/
show errors package body ehrp2biis_update

begin
    for compilation_error in (
        select 1 from user_errors
        where name = 'EHRP2BIIS_UPDATE' and attribute = 'ERROR'
    ) loop
        raise_application_error(-20001, 'EHRP2BIIS_UPDATE did not compile; see SHOW ERRORS output.');
    end loop;
end;
/
