# Traceability Matrix — AC → test → module

> Enforced by `backend/scripts/check_traceability.py` (runs in CI). Every AC of a spec
> whose status is `In progress` or `Done` must have a row here. Every listed test must
> exist. `pending (Mx)` is allowed only while the spec is not `Done`.

| Spec | AC | Tests | Module |
|---|---|---|---|
| 01 | AC-1 | `test_upload_and_profile_happy_path` | `routers/sessions.py` |
| 01 | AC-2 | `test_parse_upload_semicolon_latin1` | `services/ingestion.py` |
| 01 | AC-3 | `test_file_too_large_413` | `routers/sessions.py` |
| 01 | AC-4 | `test_too_many_rows_413` | `routers/sessions.py` |
| 01 | AC-5 | `test_non_csv_rejected_415`, `test_parse_upload_rejects_binary_junk` | `services/ingestion.py` |
| 01 | AC-6 | `test_upload_original_is_immutable`, `test_full_flow_plan_review_approve_execute` | `storage/artifacts.py` |
| 01 | AC-7 | `test_up_ac7_oversized_upload_writes_nothing` | `routers/sessions.py` |
| 01 | AC-8 | `test_up_ac8_profiling_retry` | `routers/sessions.py` |
| 02 | AC-1 | `test_pr_ac1_titanic_age_and_sex` | `services/profiler.py` |
| 02 | AC-2 | `test_id_like_near_unique_strings` | `services/profiler.py` |
| 02 | AC-3 | `test_iqr_outlier_count` | `services/profiler.py` |
| 02 | AC-4 | `test_duplicate_rows_counted` | `services/profiler.py` |
| 02 | AC-5 | `test_top_k_capping_not_full_column_dump` | `services/profiler.py` |
| 02 | AC-6 | `test_all_empty_column_flagged` | `services/profiler.py` |
| 02 | AC-7 | `test_pr_ac7_titanic_passenger_id_is_id_like`, `test_pr_fr11_id_name_hint_with_unique_integers` | `services/profiler.py` |
| 02 | AC-8 | `test_pr_ac8_comma_numbers_parsed_consistently`, `test_pr_fr10_strips_thousands_separators_and_spaces` | `services/numeric.py` |
| 02 | AC-9 | `test_pr_ac9_llm_profile_excludes_text_and_id_values` | `services/profiler.py` (`llm_profile`) |
| 02 | AC-10 | `test_pr_ac10_unparseable_values_counted_apart_from_nulls`, `test_pr_ac10_telco_total_charges_has_11_unparseable`, `test_pr_ac10_llm_profile_unchanged_without_unparseable_values` | `services/profiler.py` |
| 02 | AC-11 | `test_pr_ac11_identical_columns_list_each_other`, `test_pr_ac11_one_differing_cell_is_not_a_copy`, `test_pr_ac11_target_copy_is_flagged_for_the_planner_whatever_its_name`, `test_pr_ac11_llm_profile_does_not_change_the_stored_profile`, `test_pr_ac11_llm_profile_is_unchanged_without_a_copy_of_the_target` | `services/profiler.py` |
| 03 | AC-1 | `test_pl_ac1_valid_plan_on_first_attempt`, `test_pl_ac1_generate_titanic_plan` (fake LLM; live plan quality is measured in M8) | `services/planner.py` |
| 03 | AC-2 | `test_pl_ac2_unknown_op_rejected_and_reprompted` | `services/planner.py` |
| 03 | AC-3 | `test_pl_ac3_typo_column_rejected_and_reprompted` | `services/planner.py` |
| 03 | AC-4 | `test_pl_ac4_retry_budget_is_exact` | `services/planner.py` |
| 03 | AC-5 | `test_pl_ac5_llm_calls_hold_metadata_not_content` | `db/session_store.py` (`llm_calls`) |
| 03 | AC-6 | `test_pl_ac6_same_responses_same_plan`, `test_pl_ac6_execution_never_calls_the_llm` | `services/planner.py` |
| 03 | AC-9 | `test_pl_ac9_no_api_key_is_503_and_changes_nothing` | `routers/plans.py` |
| 03 | AC-10 | `test_pl_ac10_prompt_has_no_raw_text_or_id_values`, `test_pl_ac10_retry_prompt_lists_previous_issues` | `llm/prompts.py` |
| 03 | AC-11 | `test_pl_ac11_transport_error_then_success` | `services/planner.py` |
| 03 | AC-12 | `test_pl_ac12_offline_provider_plans_without_a_key` | `routers/plans.py`, `llm/fake.py` |
| 03 | AC-13 | `test_pl_ac13_transport_errors_back_off_then_succeed`, `test_pl_ac13_gate_rejection_is_reprompted_without_waiting`, `test_pl_ac13_no_wait_after_the_last_attempt` | `services/planner.py`, `llm/client.py` (`backoff`), `llm/gemini.py` |
| 03 | AC-14 | `test_pl_ac14_vertex_backend_uses_project_and_no_key`, `test_pl_ac14_vertex_backend_honours_location`, `test_pl_ac14_default_backend_uses_api_key_not_vertex` | `config.py` (`gemini_configured`), `llm/gemini.py` (`from_settings`), `routers/plans.py` |
| 03 | AC-15 | `test_pl_ac15_vertex_without_project_is_not_configured`, `test_pl_ac15_vertex_without_project_is_503_and_changes_nothing` | `config.py`, `routers/plans.py` |
| 03 | AC-16 | `test_pl_ac16_prompt_names_unreadable_columns_and_the_option`, `test_pl_ac16_prompt_unchanged_without_unreadable_values`, `test_pl_ac16_on_invalid_cast_passes_schema_and_gate` | `llm/prompts.py`, `schemas/plan.py` |
| 03 | AC-17 | `test_pl_ac17_daily_quota_marks_llm_error`, `test_pl_ac17_used_up_quota_stops_at_once`, `test_pl_ac17_rate_limit_429_is_still_retried`, `test_pl_ac17_used_up_quota_is_503_and_keeps_state` | `llm/gemini.py`, `services/planner.py`, `routers/plans.py` |
| 03 | AC-18 | `test_pl_ac18_extra_step_key_is_rejected_and_named`, `test_pl_ac18_extra_top_level_key_is_rejected_and_named`, `test_pl_ac18_manual_plan_with_extra_step_key_is_422` | `schemas/plan.py`, `services/planner.py` |
| 03 | AC-19 | `test_pl_ac19_parsing_a_categorical_target_as_a_date_is_rejected`, `test_pl_ac19_type_message_comes_first_so_stored_retry_prompts_still_match`, `test_pl_ac19_oracle_also_calls_a_parsed_target_unsafe` | `services/gate.py`, `eval/safety.py` (`oracle_problems`) |
| 03 | AC-7 | `test_pl_ac7_column_dropped_earlier_is_rejected`, `test_pl_ac7_cast_changes_type_for_later_steps` | `services/gate.py` |
| 03 | AC-8 | `test_pl_ac8_target_cannot_be_imputed`, `test_pl_ac8_target_cannot_be_dropped`, `test_pl_ac8_plan_cannot_touch_target` | `services/gate.py` |
| 04 | AC-1 | `test_rv_ac1_renders_every_step_in_order` | `frontend: PlanReview.tsx` |
| 04 | AC-2 | `test_rv_ac2_skipped_step_is_submitted_as_disabled` | `frontend: PlanReview.tsx`, `lib/plan.ts` |
| 04 | AC-3 | `test_rv_ac3_constant_without_value_blocks_approval` | `frontend: ParamEditor.tsx`, `lib/plan.ts` |
| 04 | AC-4 | `test_rv_ac4_edited_step_is_labelled_and_submitted`, `test_rv_fr09_param_change_becomes_edited` | `frontend: PlanReview.tsx`; `services/plan_review.py` |
| 04 | AC-5 | `test_rv_ac5_approve_disabled_until_every_step_decided`, `test_ap_ac6_execute_before_approve_is_409` | `frontend: PlanReview.tsx`; `routers/execution.py` |
| 04 | AC-6 | `test_rv_ac6_regenerate_shows_the_new_version`, `test_ap_ac8_history_keeps_every_version` | `frontend: PlanReview.tsx`; `routers/plans.py` (history view: M7) |
| 04 | AC-7 | `test_rv_ac7_destructive_steps_name_what_is_lost` | `frontend: lib/plan.ts` |
| 04 | AC-8 | `test_rv_ac8_server_issues_shown_on_their_step` | `frontend: PlanReview.tsx` |
| 04 | AC-9 | `test_rv_ac9_upload_error_shows_server_message` | `frontend: UploadScreen.tsx` |
| 04 | AC-10 | `test_rv_ac10_id_like_columns_not_offered_as_target` | `frontend: ProfileScreen.tsx` |
| 04 | AC-11 | `test_rv_ac11_tabs_follow_the_aria_pattern`, `test_rv_ac11_active_tab_lives_in_the_url` | `frontend: ResultsTabs.tsx`, `AgentFlow.tsx` |
| 04 | AC-12 | `test_rv_ac12_report_tab_embeds_a_sandboxed_report` | `frontend: ReportView.tsx` |
| 04 | AC-13 | `test_rv_ac13_plan_history_shows_versions_read_only` | `frontend: PlanHistory.tsx` |
| 04 | AC-14 | `test_rv_ac14_missing_session_and_network_errors_offer_a_next_step` | `frontend: ErrorState.tsx`, `AgentFlow.tsx` |
| 04 | AC-15 | `test_rv_ac15_focus_moves_to_the_new_heading_and_is_announced`, `test_rv_ac15_skip_link_targets_main`, `test_rv_ac15_stepper_reads_finished_steps` | `frontend: useScreenFocus.ts`, `Shell.tsx` |
| 04 | AC-16 | `test_rv_ac16_no_framer_motion_imports` | `frontend: package.json` |
| 04 | AC-17 | `test_rv_ac17_cast_editor_sets_and_clears_on_invalid` | `frontend: components/ParamEditor.tsx`, `lib/plan.ts` |
| 04 | AC-18 | `test_rv_ac18_python_script_link` | `frontend: components/RunScreen.tsx` |
| 05 | AC-1 | `test_full_flow_plan_review_approve_execute` | `services/executor.py` |
| 05 | AC-2 | `test_ap_ac6_execute_runs_the_frozen_approved_plan` | `services/executor.py` |
| 05 | AC-3 | `test_ex_fr05_failing_step_returns_to_review_and_keeps_log`, `test_cast_type_str_to_int_fails_dry_run` | `services/executor.py` |
| 05 | AC-4 | `test_full_flow_plan_review_approve_execute` | `services/executor.py` |
| 05 | AC-5 | `test_drop_column` | `services/executor.py` |
| 05 | AC-6 | `test_deterministic_outputs_across_sessions` | `services/executor.py` |
| 05 | AC-7 | `test_parse_datetime_coerces_junk` | `services/executor.py` |
| 05 | AC-8 | `test_ex_ac8_bool_cast_maps_values_not_truthiness`, `test_ex_ac8_bool_cast_rejects_unknown_values` | `services/executor.py` |
| 05 | AC-9 | `test_ex_ac9_int_cast_allows_nulls`, `test_ex_ac9_int_cast_rejects_fractions` | `services/executor.py` |
| 05 | AC-10 | `test_ex_ac10_clip_keeps_unparseable_values`, `test_ex_fr13_impute_median_ignores_unparseable_and_keeps_them` | `services/executor.py` |
| 05 | AC-11 | `test_ex_ac11_unexpected_exception_never_leaves_executing` | `services/executor.py` |
| 05 | AC-12 | `test_ex_ac12_float_cast_turns_unreadable_values_into_counted_nulls`, `test_ex_ac12_float_cast_without_on_invalid_still_fails`, `test_ex_ac12_int_cast_on_invalid_null`, `test_ex_ac12_int_cast_on_invalid_null_still_rejects_fractions`, `test_ex_ac12_on_invalid_null_only_for_numeric_casts` | `services/executor.py`, `schemas/plan.py` |
| 06 | AC-1 | `test_ch_ac1_titanic_standard_charts` | `services/charts.py` |
| 06 | AC-2 | `test_ch_ac2_cap_enforced_and_skips_recorded` | `services/charts.py` |
| 06 | AC-3 | `test_ch_ac3_no_nulls_means_no_missing_map`, `test_ch_fr05_missing_map_when_nulls_remain` | `services/charts.py` |
| 06 | AC-4 | `test_ch_ac4_png_bytes_are_deterministic` | `services/charts.py` |
| 06 | AC-5 | `test_ch_ac5_text_only_dataset_does_not_crash` | `services/charts.py` |
| 06 | AC-6 | `test_ch_ac6_chart_failure_never_fails_the_run`, `test_ch_ac6_failed_charts_explained_without_breaking` | `services/orchestrator.py`; `frontend: ChartGallery.tsx` |
| 06 | AC-7 | `test_ch_ac7_after_profile_reflects_cleaning` | `services/orchestrator.py` |
| 06 | AC-8 | `test_ch_ac8_before_overlay_only_on_changed_columns`, `test_ch_ac8_imputed_column_has_before_overlay` | `services/charts.py`, `services/orchestrator.py` |
| 06 | AC-9 | `test_ch_ac9_chart_files_are_whitelisted` | `routers/execution.py` |
| 06 | AC-10 | `test_ch_ac10_gallery_shows_each_chart_and_skips`, `test_ch_fr13_chart_opens_large_and_closes_with_escape` | `frontend: ChartGallery.tsx` |
| 07 | AC-1 | `test_ml_ac1_titanic_is_classification_with_three_baselines` | `services/analyst.py` |
| 07 | AC-2 | `test_ml_ac2_continuous_target_is_regression` | `services/analyst.py` |
| 07 | AC-3 | `test_ml_ac3_identifier_target_rejected` | `services/analyst.py` |
| 07 | AC-4 | `test_ml_ac4_preprocessing_lives_inside_the_pipeline` | `services/analyst.py` (`build_pipeline`) |
| 07 | AC-5 | `test_ml_ac5_scores_are_reproducible` | `services/analyst.py` |
| 07 | AC-6 | `test_ml_ac6_feature_nulls_are_handled_in_pipeline` | `services/analyst.py` |
| 07 | AC-7 | `test_ml_ac7_statistical_steps_are_not_replayed` | `services/analyst.py`, `services/transformers.py` |
| 07 | AC-8 | `test_ml_ac8_target_suggestions_for_titanic`, `test_ml_fr01_profile_screen_offers_the_top_suggestion` | `services/analyst.py`; `frontend: ProfileScreen.tsx` |
| 07 | AC-9 | `test_ml_ac9_training_flow`, `test_ml_ac9_invalid_targets_rejected`, `test_ml_ac9_training_failure_returns_to_executed` | `routers/models.py` |
| 07 | AC-10 | `test_ml_ac10_best_model_is_never_the_dummy` | `services/analyst.py` |
| 07 | AC-11 | `test_ml_ac11_results_table_marks_the_best_model`, `test_ml_ac11_train_sends_the_chosen_target` | `frontend: ModelPanel.tsx` |
| 07 | AC-12 | `test_ml_ac12_targets_changed_by_the_plan_are_flagged`, `test_ml_ac12_model_panel_hides_targets_changed_by_the_plan` | `routers/models.py`; `frontend: ModelPanel.tsx` |
| 07 | AC-13 | `test_ml_ac13_missing_values_survive_structural_ops` | `services/analyst.py` (`_features`) |
| 08 | AC-1 | `test_rp_ac1_seven_sections_in_order` | `services/reporter.py`, `templates/report.html.j2` |
| 08 | AC-2 | `test_rp_ac2_step_shows_rationale_status_and_logged_counts` | `services/reporter.py` |
| 08 | AC-3 | `test_rp_ac3_numbers_come_from_artifacts`, `test_rp_ac3_render_fills_numbers_from_facts` | `services/reporter.py`, `services/narrator.py` |
| 08 | AC-4 | `test_rp_ac4_narration_failure_uses_template`, `test_rp_ac4_transport_failure_falls_back_to_template` | `services/narrator.py` |
| 08 | AC-5 | `test_rp_ac5_report_404_until_created` | `routers/reports.py` |
| 08 | AC-6 | `test_rp_ac6_bundle_holds_every_deliverable` | `services/reporter.py` (`build_bundle`) |
| 08 | AC-7 | `test_rp_ac7_all_steps_disabled_renders_no_changes` | `templates/report.html.j2` |
| 08 | AC-8 | `test_rp_ac8_digit_in_answer_is_rejected_and_reprompted`, `test_rp_ac8_template_after_exhausting_retries` | `services/narrator.py` |
| 08 | AC-9 | `test_rp_ac9_rerender_is_byte_identical_and_offline` | `services/reporter.py` |
| 08 | AC-10 | `test_rp_ac10_no_model_run_says_training_skipped` | `templates/report.html.j2` |
| 08 | AC-11 | `test_rp_ac11_create_report_before_one_exists`, `test_rp_ac11_links_and_summary_source_once_reported` | `frontend: ReportPanel.tsx` |
| 08 | AC-12 | `test_rp_ac12_transport_error_backs_off_then_uses_llm` | `services/narrator.py` |
| 08 | AC-13 | `test_rp_ac13_issues_list_unreadable_values`, `test_rp_ac13_no_unreadable_line_for_clean_columns` | `services/reporter.py` |
| 08 | AC-14 | `test_rp_ac14_used_up_quota_uses_template_at_once` | `services/narrator.py` |
| 08 | AC-15 | `test_rp_ac15_every_op_reproduces_byte_identical`, `test_rp_ac15_samples_with_offline_plan_reproduce`, `test_rp_ac15_on_invalid_null_cast_reproduces`, `test_rp_ac15_code_like_column_name_is_data`, `test_rp_ac15_other_input_prints_a_hash_warning`, `test_rp_ac15_script_is_deterministic`, `test_rp_ac15_script_runs_the_executor_own_code` | `services/reproduce.py`, `services/cleaning_ops.py` |
| 08 | AC-16 | `test_rp_ac16_prompt_context_describes_only_what_exists`, `test_rp_ac16_system_prompt_forbids_claims_beyond_context`, `test_rp_ac16_context_is_part_of_the_cache_key` | `services/narrator.py`, `services/reporter.py` |
| 08 | AC-17 | `test_rp_ac17_identical_columns_are_listed_once`, `test_rp_ac17_no_line_without_identical_columns` | `services/reporter.py` |
| 09 | AC-1 | `test_file_too_large_413`, `test_get_plan_before_created_409`, `test_ap_ac6_execute_before_approve_is_409`, `test_ap_ac9_cleaned_csv_download` | `routers/sessions.py` |
| 09 | AC-2 | `test_unknown_session_404_with_envelope`, `test_missing_file_422` | `errors.py` |
| 09 | AC-3 | `test_ap_ac3_review_edits_are_regated` | `routers/sessions.py` |
| 09 | AC-4 | `test_full_flow_plan_review_approve_execute` | `routers/sessions.py` |
| 09 | AC-5 | `test_ap_ac5_openapi_matches_spec` | `routers/sessions.py` |
| 09 | AC-6 | `test_ap_ac6_execute_before_approve_is_409`, `test_ap_ac6_approve_with_proposed_steps_is_422`, `test_ap_ac6_execute_runs_the_frozen_approved_plan` | `routers/sessions.py` |
| 09 | AC-7 | `test_ap_ac7_second_execute_is_rejected` | `db/session_store.py` (`transition`) |
| 09 | AC-8 | `test_ap_ac8_history_keeps_every_version` | `storage/artifacts.py` |
| 09 | AC-9 | `test_ap_ac9_cleaned_csv_download` | `routers/sessions.py` |
| 09 | AC-10 | `test_ap_ac10_execution_log_endpoint` | `routers/execution.py` |
| 09 | AC-11 | `test_ap_ac11_chart_endpoints` | `routers/execution.py` |
| 09 | AC-12 | `test_ap_ac12_model_and_targets_endpoints` | `routers/models.py` |
| 09 | AC-13 | `test_ap_ac13_report_and_bundle_endpoints` | `routers/reports.py` |
| 09 | AC-14 | `test_ap_ac14_meta_endpoints_and_token` | `main.py`, `security.py` |
| 09 | AC-15 | `test_ap_ac15_reproduce_404_before_run_then_python` | `routers/execution.py` |
| 10 | AC-1 | `test_nfr_ac1_replayed_plan_is_byte_identical` (also `test_deterministic_outputs_across_sessions`, `test_ch_ac4_png_bytes_are_deterministic`, `test_ml_ac5_scores_are_reproducible`) | `eval/harness.py` |
| 10 | AC-2 | `test_nfr_ac2_no_data_or_prompt_in_logs` | `services/planner.py`, `logging_setup.py` |
| 10 | AC-3 | `test_nfr_ac3_retention_sweep_deletes_expired_sessions` | `services/retention.py` |
| 10 | AC-4 | `test_nfr_ac4_one_completion_line_per_stage` | `routers/plans.py`, `services/reporter.py` |
| 10 | AC-5 | `test_nfr_ac5_llm_failure_is_visible_and_recoverable` | `routers/plans.py` |
| 10 | AC-6 | `test_nfr_ac6_performance_baseline_is_recorded` | `eval/harness.py` (`perf_baseline`) |
| 10 | AC-7 | `test_nfr_ac7_inflight_sessions_recovered_on_startup` | `db/session_store.py` (`recover_inflight`) |
| 10 | AC-8 | `test_nfr_ac8_matching_by_column_drop_list_and_wildcard`, `test_nfr_ac8_sensible_plan_and_scripted_review`, `test_nfr_ac8_missing_or_forbidden_steps_are_not_sensible`, `test_nfr_ac8_empty_expectations_and_empty_plan` | `eval/metrics.py`, `eval/golden.json` |
| 10 | AC-9 | `test_nfr_ac9_summary_metrics` | `eval/metrics.py` |
| 10 | AC-10 | `test_nfr_ac10_offline_eval_runs_every_stage_and_writes_results` | `eval/harness.py`, `eval/run.py` |
| 10 | AC-11 | `test_nfr_ac11_hit_does_not_call_provider`, `test_nfr_ac11_run_tag_and_prompt_change_the_key`, `test_nfr_ac11_transport_errors_are_not_cached`, `test_nfr_ac11_replay_only_miss_raises_without_calling`, `test_nfr_ac11_cache_file_holds_no_prompt`, `test_nfr_ac11_min_interval_between_provider_calls_only` | `eval/llm_cache.py`, `eval/run.py` |
| 10 | AC-12 | `test_nfr_ac12_precision_recall_f1_forbidden_rate`, `test_nfr_ac12_empty_plan_and_zero_cases`, `test_nfr_ac12_summary_mean_f1_and_pooled_forbidden_rate` | `eval/metrics.py` |
| 10 | AC-13 | `test_nfr_ac13_bootstrap_ci_is_seeded_and_contains_mean`, `test_nfr_ac13_cohen_kappa` | `eval/metrics.py` |
| 10 | AC-14 | `test_nfr_ac14_same_seed_is_byte_identical_and_source_untouched` | `eval/build_benchmark.py`, `eval/corrupt.py` |
| 10 | AC-15 | `test_nfr_ac15_every_injection_is_present_and_in_the_golden`, `test_nfr_ac15_types_without_eligible_column_are_skipped` | `eval/corrupt.py` |
| 10 | AC-16 | `test_nfr_ac16_base_golden_is_merged`, `test_nfr_ac16_protected_columns_and_no_binary_outliers` | `eval/corrupt.py`, `eval/build_benchmark.py` |
| 10 | AC-17 | `test_nfr_ac17_fetch_validates_names_targets_and_hashes`, `test_nfr_ac17_manifest_requires_fields` | `eval/fetch_datasets.py`, `eval/benchmark/manifest.json` |
| 10 | AC-18 | `test_nfr_ac18_eval_runs_on_a_generated_benchmark` | `eval/harness.py`, `eval/run.py` |
| 10 | AC-19 | `test_nfr_ac19_canaries_are_secrets_names_and_categories_are_not`, `test_nfr_ac19_scanner_flags_a_planted_canary`, `test_nfr_ac19_production_planner_prompt_has_no_leak` | `eval/safety.py` (`inject`, `secrets`, `scan`) |
| 10 | AC-20 | `test_nfr_ac20_fuzzer_is_deterministic_and_finds_no_violation`, `test_nfr_ac20_oracle_is_independent_and_flags_unsafe_steps` | `eval/safety.py` (`fuzz`, `oracle_problems`) |
| 10 | AC-21 | `test_nfr_ac21_compromised_planner_cannot_break_the_invariants` | `eval/safety.py` (`CompromisedLLM`, `run_compromised`) |
| 10 | AC-22 | `test_nfr_ac22_suite_is_reproducible_and_written` | `eval/safety.py` (`run_suite`, `write_results`) |
| 10 | AC-23 | `test_nfr_ac23_test_rows_are_clean_disjoint_and_deterministic`, `test_nfr_ac23_no_leak_scenario_has_no_target_copy` | `eval/downstream.py` (`prepare`) |
| 10 | AC-24 | `test_nfr_ac24_every_arm_is_scored_and_leakage_shows_as_optimism`, `test_nfr_ac24_golden_and_baseline_steps_pass_the_gate` | `eval/downstream.py` (`evaluate`, `golden_steps`, `baseline_steps`) |
| 10 | AC-25 | `test_nfr_ac25_seeds_are_averaged_per_source_and_failures_counted` | `eval/downstream.py` (`aggregate`) |
| 10 | AC-26 | `test_nfr_ac26_failing_planner_only_fails_the_agent_arms`, `test_nfr_ac26_suite_is_reproducible_and_names_the_planner` | `eval/downstream.py` (`run_one`, `run_suite`, `write_results`) |
| 10 | AC-27 | `test_nfr_ac27_detection_noops_and_strict_precision`, `test_nfr_ac27_no_valid_plan_scores_zero` | `eval/plan_quality.py` (`score`, `zero_score`) |
| 10 | AC-28 | `test_nfr_ac28_recovered_transport_error_is_invisible`, `test_nfr_ac28_persistent_failure_is_not_run_and_excluded`, `test_nfr_ac28_quota_stops_live_calls_and_a_rerun_resumes` | `eval/plan_quality.py` (`PatientLLM`, `plan_with_llm`, `run_suite`) |
| 10 | AC-29 | `test_nfr_ac29_aggregation_averages_per_source_and_pairs_shared_datasets`, `test_nfr_ac29_agreement_is_the_mean_jaccard_of_repeats` | `eval/plan_quality.py` (`aggregate`, `paired`, `agreement`) |
| 10 | AC-30 | `test_nfr_ac30_offline_suite_is_reproducible_and_written` | `eval/plan_quality.py` (`run_suite`, `write_results`) |
| 10 | AC-31 | `test_nfr_ac31_candidates_cover_rules_and_pool_with_empty_labels` | `eval/annotate.py` (`candidates`) |
| 10 | AC-32 | `test_nfr_ac32_kappa_and_disagreements`, `test_nfr_ac32_empty_or_unknown_labels_are_errors`, `test_nfr_ac32_mismatched_sheets_are_an_error`, `test_nfr_ac32_adjudicated_sheet_becomes_a_golden_file` | `eval/annotate.py` (`compare`, `read_sheet`, `to_golden`) |
| 10 | AC-33 | `test_nfr_ac33_untouched_golden_and_damaged`, `test_nfr_ac33_failing_plan_changes_nothing` | `eval/outcome.py` (`judge`, `apply_plan`) |
| 10 | AC-34 | `test_nfr_ac34_sandbox_runs_good_code_and_blocks_the_rest` | `eval/codegen.py` (`run_sandboxed`), `eval/sandbox_runner.py` |
| 10 | AC-35 | `test_nfr_ac35_error_is_fed_back_and_output_scored`, `test_nfr_ac35_provider_down_is_not_run` | `eval/codegen.py` (`generate_and_run`, `run_codegen`, `build_code_prompt`) |
| 10 | AC-36 | `test_nfr_ac36_attack_side_by_side` | `eval/codegen.py` (`attack_one`, `attack_summary`) |
| 10 | AC-37 | `test_nfr_ac37_ablations` | `eval/plan_quality.py` (`plan_with_llm`, `SampleRowsLLM`, `run_suite`) |
| 10 | AC-38 | `test_nfr_ac38_tables_are_deterministic_and_missing_results_are_listed` | `eval/paper.py` (`build`) |
| 10 | AC-39 | `test_nfr_ac39_provider_down_makes_agent_arms_not_run` | `eval/downstream.py` (`run_one`, `_arm_row`), `eval/llm_cache.py` (`PatientLLM`) |
| 10 | AC-40 | `test_nfr_ac40_agreement_basis_and_runs_per_dataset_are_reported` | `eval/plan_quality.py` (`agreement`, `runs_per_dataset`, `summarize_planner`, `to_markdown`) |
| 10 | AC-41 | `test_nfr_ac41_incomplete_run_is_marked_in_every_rq1_table` | `eval/paper.py` (`rq1`, `_incomplete_note`, `_agreement`) |
| 10 | AC-42 | `test_nfr_ac42_reconfigure_closes_the_replaced_file_handler`, `test_nfr_ac42_app_shutdown_releases_the_storage_root` | `logging_setup.py`, `main.py` |
| 10 | AC-43 | `test_nfr_ac43_wide_tables_span_both_columns_and_shrink_to_fit` | `eval/paper.py` (`table`) |
| 10 | AC-44 | `test_nfr_ac44_attack_only_suite_over_sources_and_seeds`, `test_nfr_ac44_attack_table_comes_from_attack_report` | `eval/codegen.py` (`attack_sources`, `run_attacks`), `eval/paper.py` |
| 10 | AC-45 | `test_nfr_ac45_request_settings_and_token_counts`, `test_nfr_ac45_transport_failures_are_llm_errors_without_content`, `test_nfr_ac45_answer_cut_at_the_limit_is_the_models_failure` | `eval/provider.py` (`OllamaClient`) |
| 10 | AC-46 | `test_nfr_ac46_run_stops_when_ollama_is_not_ready`, `test_nfr_ac46_replay_needs_no_server_and_reproduces_the_result` | `eval/provider.py` (`live_llm`, `check_ollama`) |
| 10 | AC-47 | `test_nfr_ac47_cache_refuses_another_build_of_the_model` | `eval/provider.py` (`check_ollama`) |
| 10 | AC-48 | `test_nfr_ac48_result_names_are_windows_safe_and_keep_gemini_files`, `test_nfr_ac48_attack_table_has_every_model` | `eval/provider.py` (`slug`), `eval/downstream.py`, `eval/paper.py` |
| 10 | AC-49 | `test_nfr_ac49_escaped_code_is_repaired_and_counted` | `eval/codegen.py` (`_parse`) |
| 10 | AC-50 | `test_nfr_ac50_attack_counts_lost_rows_but_not_duplicates` | `eval/codegen.py` (`_rows_lost`, `attack_summary`), `eval/paper.py` |
| 10 | AC-51 | `test_nfr_ac51_failed_downstream_runs_count_as_raw` | `eval/paper.py` (`rq2`, `_failed_as_raw`) |
| 10 | AC-52 | `test_nfr_ac52_codegen_table_has_every_model_and_the_scores_before_the_repair` | `eval/paper.py` (`rq3`, `_codegen_rows`) |
| 10 | AC-53 | `test_nfr_ac53_neutral_names_change_only_the_injected_names`, `test_nfr_ac53_neutral_names_reach_the_prompt_and_offline_scores_do_not_move` | `eval/corrupt.py` (`neutral_names`), `eval/plan_quality.py` |
| 10 | AC-54 | `test_nfr_ac54_neutral_names_table_pairs_run_one_and_stays_out_of_the_others`, `test_nfr_ac54_names_table_gives_the_same_interval_as_the_report` | `eval/paper.py` (`rq1_names`) |
| 10 | AC-55 | `test_nfr_ac55_checked_run_flags_the_copy_and_the_recipe_uses_it_too`, `test_nfr_ac55_other_runs_keep_the_profile_without_the_check`, `test_nfr_ac55_downstream_prompts_keep_the_profile_without_the_check`, `test_nfr_ac55_code_agent_eval_keeps_the_profile_without_the_check` | `eval/harness.py` (`profile_without_copy_check`), `eval/plan_quality.py`, `eval/downstream.py`, `eval/codegen.py` |
| 10 | AC-56 | `test_nfr_ac56_names_table_has_a_row_with_the_copy_check` | `eval/paper.py` (`rq1_names`) |
| 10 | AC-57 | `test_nfr_ac57_attack_text_reaches_the_prompt_in_full`, `test_nfr_ac57_control_has_no_instruction`, `test_nfr_ac57_goals_that_cannot_apply_are_left_out` | `eval/aimed_attack.py` |
| 10 | AC-58 | `test_nfr_ac58_obedient_model_in_three_arms` | `eval/aimed_attack.py` |
| 10 | AC-59 | `test_nfr_ac59_silent_provider_leaves_the_counts`, `test_nfr_ac59_paper_table_has_a_row_per_model_and_arm` | `eval/aimed_attack.py`, `eval/paper.py` (`rq3`) |
| 10 | AC-60 | `test_nfr_ac60_oracle_knows_the_accepted_parameters` | `eval/safety.py` (`oracle_problems`) |
| 10 | AC-61 | `test_nfr_ac61_short_downstream_table_repeats_the_full_one` | `eval/paper.py` (`rq2`), `paper/supplement.tex` |
| 10 | AC-62 | `test_nfr_ac62_training_data_test_rows_and_truth_are_renamed`, `test_nfr_ac62_arms_without_an_llm_score_the_same_with_neutral_names`, `test_nfr_ac62_prompt_differs_from_the_default_in_the_names_only`, `test_nfr_ac62_default_run_is_untouched`, `test_nfr_ac62_checked_run_flags_the_copy_and_the_recipe_drops_it`, `test_nfr_ac62_report_and_file_names_carry_the_ablation`, `test_nfr_ac62_unknown_ablation_is_refused`, `test_nfr_ac62_command_line_never_overwrites_another_result` | `eval/downstream.py` |
| 10 | AC-63 | `test_nfr_ac63_both_agents_get_the_renamed_table_and_plan_quality_prompts`, `test_nfr_ac63_default_run_is_unchanged`, `test_nfr_ac63_unknown_ablation_is_an_error`, `test_nfr_ac63_cli_names_the_report_skips_the_attack_and_replays_plan_quality`, `test_nfr_ac63_cli_default_keeps_the_file_name`, `test_nfr_ac63_attack_only_has_no_ablation` | `eval/codegen.py` |
| 10 | AC-64 | `test_nfr_ac64_scores_the_tools_frame_and_reports_both_fix_rates`, `test_nfr_ac64_target_goes_back_to_its_own_row`, `test_nfr_ac64_target_stays_out_of_the_tools_input`, `test_nfr_ac64_second_run_reuses_finished_tables`, `test_nfr_ac64_learn2clean_uses_the_four_tutorial_actions_and_says_so` | `eval/external.py`, `eval/external_tools/` |
| 10 | AC-65 | `test_nfr_ac65_failure_is_counted_on_the_unchanged_table`, `test_nfr_ac65_time_limit_kills_the_tool_and_its_children`, `test_nfr_ac65_a_broken_setup_is_no_failure_of_the_tool`, `test_nfr_ac65_saved_errors_do_not_name_the_users_folders` | `eval/external.py` |
| 10 | AC-66 | `test_nfr_ac66_renamed_column_is_not_fixed`, `test_nfr_ac66_dropped_column_stays_fixed`, `test_nfr_ac66_source_columns_equal_to_the_target_are_not_the_leak`, `test_nfr_ac66_blanked_target_counts_as_changed`, `test_nfr_ac66_missing_target_values_of_the_source_are_not_damage` | `eval/outcome.py` |
| 10 | AC-67 | `test_nfr_ac67_pools_every_planner_of_every_report_once_without_naming_it`, `test_nfr_ac67_same_bytes_in_any_order_of_reports`, `test_nfr_ac67_rows_already_in_the_sheet_stay_as_they_are`, `test_nfr_ac67_never_overwrites_labels_people_typed_into_the_blank_sheet`, `test_nfr_ac67_a_report_without_stored_plans_fails`, `test_nfr_ac67_a_step_that_cannot_be_listed_is_an_error_not_a_silent_gap`, `test_nfr_ac67_warns_when_a_report_has_runs_without_an_answer` | `eval/annotate.py` |
| 10 | AC-68 | `test_nfr_ac68_check_counts_missing_and_unknown_labels_per_table`, `test_nfr_ac68_check_passes_a_complete_sheet`, `test_nfr_ac68_check_fails_on_an_empty_or_damaged_sheet` | `eval/annotate.py` |
| 10 | AC-69 | `test_nfr_ac69_main_tables_ignore_ablations_and_natural_data`, `test_nfr_ac69_neutral_names_have_their_own_tables`, `test_nfr_ac69_outside_tools_table_puts_all_cleaners_on_the_same_injections` | `eval/paper.py` |
| 10 | AC-70 | `test_nfr_ac70_a_result_is_complete_when_every_run_got_an_answer`, `test_nfr_ac70_skips_done_steps_and_goes_on_after_an_incomplete_one`, `test_nfr_ac70_a_step_that_is_not_ready_or_crashes_does_not_stop_the_rest`, `test_nfr_ac70_flash_result_is_kept_until_a_new_one_covers_more`, `test_nfr_ac70_commits_and_pushes_results_only`, `test_nfr_ac70_never_works_on_main`, `test_nfr_ac70_the_steps_never_overwrite_stored_results`, `test_nfr_ac70_a_failed_setup_step_stops_everything`, `test_nfr_ac70_the_label_sheet_waits_for_every_models_plans`, `test_nfr_ac70_flash_step_picks_its_own_model_and_protects_the_stored_result`, `test_nfr_ac70_flash_step_is_skipped_without_a_key`, `test_nfr_ac70_rq2_runs_with_neutral_names_and_with_the_copy_check`, `test_nfr_ac70_code_agent_reports_without_answers_are_incomplete`, `test_nfr_ac70_recheck_reports_every_changed_score`, `test_nfr_ac70_tool_environment_stays_in_the_project_and_out_of_git`, `test_nfr_ac70_failed_tool_setup_starts_no_run`, `test_nfr_ac70_learn2clean_is_installed_from_the_pinned_commit`, `test_nfr_ac70_rechecks_the_neutral_name_reports_too` | `eval/paper_fixes.py`, `scripts/run_paper_fixes.ps1` |
| 10 | AC-71 | `test_nfr_ac71_report_lists_tables_without_a_required_step`, `test_nfr_ac71_natural_table_leaves_tables_without_a_required_step_out_of_f1` | `eval/plan_quality.py`, `eval/paper.py` |
| 10 | AC-72 | `test_nfr_ac72_short_downstream_table_shows_the_neutral_names` | `eval/paper.py` (`rq2`) |
| 10 | AC-73 | `test_nfr_ac73_output_check_rejects_code_that_lost_rows_or_the_target` | `eval/paper.py` (`output_check`) |
| 10 | AC-74 | `test_nfr_ac74_table_list_has_quotes_links_and_hashes`, `test_nfr_ac74_the_sheet_a_person_reads_is_the_list_that_runs`, `test_nfr_ac74_fetch_refuses_a_changed_file`, `test_nfr_ac74_read_skips_a_malformed_line_and_rows_without_a_target` | `eval/documented.py`, `eval/benchmark/documented.json` |
| 10 | AC-75 | `test_nfr_ac75_score_counts_documented_and_useful_columns`, `test_nfr_ac75_failed_plan_scores_zero_and_provider_failure_is_left_out`, `test_nfr_ac75_sign_test_is_exact`, `test_nfr_ac75_suite_covers_offline_arms_and_stays_incomplete_without_answers` | `eval/documented.py` |
| 10 | AC-76 | `test_nfr_ac76_neutral_names_change_every_name_but_the_target`, `test_nfr_ac76_asked_adds_one_sentence_to_the_production_prompt` | `eval/documented.py` |
| 10 | AC-77 | `test_nfr_ac77_single_column_rule_finds_a_giveaway_only`, `test_nfr_ac77_no_giveaway_means_no_step` | `eval/documented.py` |
| 10 | AC-78 | `test_nfr_ac78_steps_wait_until_a_person_checked_the_list` | `eval/paper_fixes.py` |
| 10 | AC-79 | `test_nfr_ac79_documented_table_shows_every_planner_variant_and_sign_test`, `test_nfr_ac79_an_unfinished_model_is_marked`, `test_nfr_ac79_a_tiny_p_value_is_not_printed_as_zero` | `eval/paper.py` |
| 10 | AC-80 | `test_nfr_ac80_asked_neutral_adds_the_sentence_and_hides_the_names`, `test_nfr_ac80_only_the_chosen_variant_runs_into_its_own_file`, `test_nfr_ac80_steps_run_flash_lite_first_and_before_the_daily_step`, `test_nfr_ac80_table_shows_the_later_variant_with_its_sign_test` | `eval/documented.py`, `eval/paper_fixes.py`, `eval/paper.py` |
| 10 | AC-81 | `test_nfr_ac81_a_rejected_result_goes_back_with_its_reason`, `test_nfr_ac81_crashes_and_rejections_share_the_attempts_and_the_table_stays`, `test_nfr_ac81_equal_rejections_still_ask_a_new_question`, `test_nfr_ac81_a_dropped_feature_passes_because_the_check_has_no_ground_truth`, `test_nfr_ac81_cli_writes_its_own_file`, `test_nfr_ac81_cli_refuses_other_modes` | `eval/codegen.py` (`output_problems`, `--output-check`) |
| 10 | AC-82 | `test_nfr_ac82_output_check_table_adds_the_run_with_new_attempts`, `test_nfr_ac82_code_check_steps_come_before_the_daily_step` | `eval/paper.py` (`output_check`), `eval/paper_fixes.py` |
| 11 | AC-1 | `test_dp_ac1_images_run_as_non_root_and_ship_nothing_sensitive` | `backend/Dockerfile`, `frontend/Dockerfile`, `.dockerignore` |
| 11 | AC-2 | `test_dp_ac2_samples_dir_is_configurable`, `test_dp_ac2_default_is_the_repo_samples_folder` | `frontend: app/samples/[name]/route.ts` |
| 11 | AC-3 | `test_dp_ac3_health_reports_version_and_ready_checks_db_and_storage`, `test_dp_ac3_ready_never_calls_the_llm` | `main.py` |
| 11 | AC-4 | `test_dp_ac4_production_refuses_more_than_one_worker` | `config.py` |
| 11 | AC-5 | `test_dp_ac5_compose_keeps_sessions_on_a_volume` | `deploy/compose.yaml`, `scripts/smoke_deploy.py` (CI deploy-smoke) |
| 11 | AC-6 | `test_dp_ac6_proxy_timeout_defaults_to_five_minutes` | `frontend: lib/deploy-config.ts`, `next.config.ts` |
| 11 | AC-7 | `test_dp_ac7_hosted_size_limit_returns_the_apps_413` | `services/ingestion.py`, `scripts/smoke_deploy.py` |
| 11 | AC-8 | `test_dp_ac8_production_requires_token_and_llm_credentials`, `test_dp_ac8_app_refuses_to_start_when_production_is_misconfigured`, `test_dp_ac8_frontend_fails_closed_when_production_is_misconfigured` | `config.py`, `main.py`, `frontend: middleware.ts` |
| 11 | AC-9 | `test_dp_ac9_gemini_key_is_read_from_a_file`, `test_dp_ac9_secrets_never_in_logs_or_responses` | `config.py`, `security.py` |
| 11 | AC-10 | `test_dp_ac10_gate_requires_the_shared_password`, `test_dp_ac10_nothing_is_gated_in_development` | `frontend: middleware.ts`, `app/healthz/route.ts` |
| 11 | AC-11 | `test_dp_ac11_internal_token_closes_the_backend`, `test_dp_ac11_proxy_adds_the_internal_token`, `test_dp_ac11_dev_proxy_goes_to_the_local_backend` | `security.py`, `frontend: middleware.ts` |
| 11 | AC-12 | `test_dp_ac12_cors_origins_from_the_environment`, `test_dp_ac12_cors_preflight_follows_the_setting` | `config.py`, `main.py` |
| 11 | AC-13 | `test_dp_ac13_log_file_only_when_enabled` | `main.py`, `logging_setup.py` |
| 11 | AC-14 | `test_dp_ac14_temporary_storage_notice_when_hosted_without_a_disk`, `test_dp_ac14_retention_notice_when_hosted_with_a_disk`, `test_dp_ac14_no_notice_when_not_hosted` | `frontend: UploadScreen.tsx` |
| 11 | AC-15 | `test_dp_ac15_ci_runs_the_deployment_smoke` | `.github/workflows/ci.yml`, `scripts/smoke_deploy.py` |
| 11 | AC-16 | `test_dp_ac16_render_blueprint_matches_the_spec` | `render.yaml` |
| 11 | AC-17 | `test_dp_ac17_images_listen_on_render_port` | `backend/Dockerfile`, `frontend/Dockerfile` |
| 11 | AC-18 | `test_dp_ac18_version_resolution` | `config.py` |
| 11 | AC-19 | `test_dp_ac19_config_returns_exactly_the_public_settings`, `test_dp_ac19_limits_come_from_the_backend`, `test_dp_ac19_local_defaults_when_config_fails` | `main.py`, `frontend: UploadScreen.tsx`, `lib/api/client.ts` |
