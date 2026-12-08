# Протокол проверок

Результаты последнего pytest взяты из results/pytest.xml. Перед каждым API-сценарием создаётся отдельная SQLite с учебным аккаунтом. Для веб-тестов запускается локальный Uvicorn. Исполняемые шаги, точные входные значения и утверждения приведены в соответствующей функции теста.

| ID | Шаги и входные значения | Ожидаемый результат | Факт | Статус |
|---|---|---|---|---|
| W01 | [test_password_change_revokes_existing_session](../tests/test_api.py) | Все утверждения сценария выполнены | 3.161 с, без ошибки | PASS |
| W02 | [test_get_list](../tests/test_api.py) | Все утверждения сценария выполнены | 1.128 с, без ошибки | PASS |
| W03 | [test_new_subject_and_recommendation](../tests/test_api.py) | Все утверждения сценария выполнены | 1.251 с, без ошибки | PASS |
| W04 | [test_create_and_read](../tests/test_api.py) | Все утверждения сценария выполнены | 1.009 с, без ошибки | PASS |
| W05 | [test_patch_persists_only_requested_fields](../tests/test_api.py) | Все утверждения сценария выполнены | 1.275 с, без ошибки | PASS |
| W06 | [test_combined_filters](../tests/test_api.py) | Все утверждения сценария выполнены | 1.322 с, без ошибки | PASS |
| W07 | [test_delete_then_404](../tests/test_api.py) | Все утверждения сценария выполнены | 1.245 с, без ошибки | PASS |
| W08 | [test_create_invalid[invalid0]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.615 с, без ошибки | PASS |
| W09 | [test_create_invalid[invalid1]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.448 с, без ошибки | PASS |
| W10 | [test_create_invalid[invalid2]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.643 с, без ошибки | PASS |
| W11 | [test_create_invalid[invalid3]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.186 с, без ошибки | PASS |
| W12 | [test_create_invalid[invalid4]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.298 с, без ошибки | PASS |
| W13 | [test_create_invalid[invalid5]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.246 с, без ошибки | PASS |
| W14 | [test_required_fields](../tests/test_api.py) | Все утверждения сценария выполнены | 1.255 с, без ошибки | PASS |
| W15 | [test_bad_patch_keeps_original[invalid0]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.490 с, без ошибки | PASS |
| W16 | [test_bad_patch_keeps_original[invalid1]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.276 с, без ошибки | PASS |
| W17 | [test_bad_patch_keeps_original[invalid2]](../tests/test_api.py) | Все утверждения сценария выполнены | 1.354 с, без ошибки | PASS |
| W18 | [test_seed_preserves_user_changes](../tests/test_api.py) | Все утверждения сценария выполнены | 1.200 с, без ошибки | PASS |
| W19 | [test_owner_authorization](../tests/test_api.py) | Все утверждения сценария выполнены | 2.436 с, без ошибки | PASS |
| W20 | [test_missing_wrong_and_expired_credentials](../tests/test_api.py) | Все утверждения сценария выполнены | 1.377 с, без ошибки | PASS |
| W21 | [test_secrets_stay_out_of_errors_and_sql_logs](../tests/test_api.py) | Все утверждения сценария выполнены | 1.269 с, без ошибки | PASS |
| W22 | [test_rollback_after_flush](../tests/test_api.py) | Все утверждения сценария выполнены | 0.795 с, без ошибки | PASS |
| W23 | [test_role_boundary](../tests/test_management.py) | Все утверждения сценария выполнены | 1.103 с, без ошибки | PASS |
| W24 | [test_actual_history](../tests/test_management.py) | Все утверждения сценария выполнены | 1.087 с, без ошибки | PASS |
| W25 | [test_register_and_malformed_json](../tests/test_management.py) | Все утверждения сценария выполнены | 2.048 с, без ошибки | PASS |
| W26 | [test_sign_in_and_task_rerun](../tests/test_web.py) | Все утверждения сценария выполнены | 7.151 с, без ошибки | PASS |
| W27 | [test_sign_out](../tests/test_web.py) | Все утверждения сценария выполнены | 1.358 с, без ошибки | PASS |
| W28 | [test_profile_update_and_password_change](../tests/test_web.py) | Все утверждения сценария выполнены | 2.887 с, без ошибки | PASS |
| W29 | [test_week_selection_and_subject_progress](../tests/test_web.py) | Все утверждения сценария выполнены | 2.109 с, без ошибки | PASS |

Для мобильных сценариев M01–M11 см. [шаги, вход и ожидаемый результат](mobile-qa.md). Общие предусловия — тестовый эмулятор, установленный APK, пустая локальная тестовая база в начале каждого сценария. Фактический результат отдельного теста указан в журнале [Espresso](results/android-native.txt), итог OK (11 tests) подтверждает прохождение всего класса.
