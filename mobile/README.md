# ЛР №10. Учебный планировщик для Android

Приложение содержит пять экранов. Главная показывает ближайшие и просроченные задачи, список поддерживает поиск и сортировку, карточка позволяет завершить и удалить задачу, формы дают добавить и изменить запись. При первом запуске в локальной SQLite создаются три примера. После закрытия приложения задачи остаются на устройстве.

## Запуск

Потребуются Android Studio, Android SDK с платформой 37.0 и Build Tools 36.0.0, JDK 17 или новее и смартфон или эмулятор с Android 14 или новее. Исходники компилируются с уровнем языка Java 17. Откройте папку `mobile` как Android-проект. При первом запуске Gradle Wrapper скачивает зависимости. Если оболочка не видит SDK, укажите `ANDROID_HOME` или откройте проект через Android Studio, чтобы IDE создала локальный `local.properties`.

Из папки `mobile` выполните команды. Если в полном пути проекта есть кириллица, как в текущей папке, начните с `powershell -ExecutionPolicy Bypass -File .\build.ps1`. Скрипт собирает копию под латинским путём и возвращает оба APK в папку проекта. Политика PowerShell меняется только на время этого процесса.

```powershell
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug
.\gradlew.bat :app:installDebug
.\gradlew.bat :app:connectedDebugAndroidTest
```

Если уже собраны два APK через `build.ps1`, можно установить их и запустить виджет-тесты через ADB. Замените `emulator-5554` на серийный номер тестового эмулятора из `adb devices`.

```powershell
adb -s emulator-5554 install -r app/build/outputs/apk/debug/app-debug.apk
adb -s emulator-5554 install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb -s emulator-5554 shell am instrument -w kz.edu.planner.test/androidx.test.runner.AndroidJUnitRunner
```

APK находится в `app/build/outputs/apk/debug/app-debug.apk`. Для установки отдельного APK можно выполнить `adb install -r app/build/outputs/apk/debug/app-debug.apk` на подключённом тестовом устройстве. Espresso очищает базу приложения перед каждым сценарием, поэтому инструментальные тесты запускайте на тестовом устройстве или эмуляторе.

[Архитектура и прототип](../docs/mobile-design.md) · [Протокол тестирования и защита](../docs/mobile-qa.md)

## Показ общего с сайтом плана

1. Запустите FastAPI на ноутбуке. Оставьте терминал открытым.
2. Запустите эмулятор в Android Studio → Device Manager. В новом PowerShell из корня проекта выполните команды ниже. При использовании готового стенда на порту 8010 замените правую часть `tcp:8000` на `tcp:8010`.
3. На главной приложения нажмите «Серверный аккаунт». Войдите под тем же пользователем, что и на сайте. Создайте задачу и откройте «Задачи» на сайте. После выхода для доступа к плану потребуется вход.
4. Для автономной работы откройте главный экран приложения. Локальные задачи хранятся в SQLite телефона отдельно от серверных.

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools/adb.exe"
& $adb devices
& $adb reverse tcp:8000 tcp:8000
& $adb install -r mobile/app/build/outputs/apk/debug/app-debug.apk
& $adb shell am start -n kz.edu.planner/.ui.MainActivity
```

Сетевой инструментальный тест создаёт временный аккаунт. Перенаправьте порт на выделенный **тестовый** API, установите тестовый APK и выполните `adb shell am instrument -w -e serverTest true -e class kz.edu.planner.ui.ServerPlanTest kz.edu.planner.test/androidx.test.runner.AndroidJUnitRunner`.
