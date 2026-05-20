import sys
import oracledb
from PyQt5.QtWidgets import (QApplication, QMainWindow, QTabWidget, QWidget,
                             QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit,
                             QPushButton, QTableWidget, QTableWidgetItem,
                             QMessageBox, QLabel, QDateTimeEdit, QComboBox,
                             QGroupBox, QCheckBox)
from PyQt5.QtCore import QDateTime
from datetime import datetime

#НАСТРОЙКИ ПОДКЛЮЧЕНИЯ
DB_USER = "SYSTEM"
DB_PASSWORD = "12345678"
DB_DSN = "localhost:1521/XEPDB1"

class DBManager:
    def __init__(self):
        self.conn = None
        self.connect()

    def connect(self):
        try:
            print("Попытка подключения к БД...")
            self.conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
            print("Подключено успешно")
            return True
        except Exception as e:
            print(f"Ошибка подключения: {e}")
            QMessageBox.critical(None, "Ошибка подключения", str(e))
            return False

    def execute_proc(self, proc_name, params=None):
        with self.conn.cursor() as cursor:
            try:
                if params:
                    cursor.callproc(proc_name, params)
                else:
                    cursor.callproc(proc_name)
                self.conn.commit()
                return True
            except Exception as e:
                self.conn.rollback()
                raise e

    def get_refcursor(self, proc_name, params=None):
        cursor = self.conn.cursor()
        try:
            if params is None:
                params = []
            out_cursor = cursor.var(oracledb.DB_TYPE_CURSOR)
            params.append(out_cursor)
            cursor.callproc(proc_name, params)
            return out_cursor.getvalue()
        except Exception as e:
            cursor.close()
            raise e

    def fetch_table(self, table_name):
        with self.conn.cursor() as cursor:
            cursor.execute(f"SELECT * FROM {table_name}")
            rows = cursor.fetchall()
            col_names = [desc[0] for desc in cursor.description]
            return col_names, rows


#Вкладка для таблиц
class EntityWidget(QWidget):
    def __init__(self, db, table_name, columns, id_column="ID", parent=None):
        super().__init__(parent)
        self.db = db
        self.table_name = table_name
        self.columns = columns
        self.id_column = id_column
        self.current_id = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.itemClicked.connect(self.on_row_selected)

        form_group = QGroupBox("Данные записи")
        form_layout = QFormLayout()
        self.inputs = {}
        for col in self.columns:
            line = QLineEdit()
            self.inputs[col] = line
            form_layout.addRow(col + ":", line)
        form_group.setLayout(form_layout)

        btn_layout = QHBoxLayout()
        btn_insert = QPushButton("Добавить")
        btn_update = QPushButton("Обновить")
        btn_delete = QPushButton("Удалить")
        btn_clear = QPushButton("Очистить форму")
        btn_refresh = QPushButton("Обновить таблицу")

        btn_insert.clicked.connect(self.insert_record)
        btn_update.clicked.connect(self.update_record)
        btn_delete.clicked.connect(self.delete_record)
        btn_clear.clicked.connect(self.clear_form)
        btn_refresh.clicked.connect(self.refresh_table)

        btn_layout.addWidget(btn_insert)
        btn_layout.addWidget(btn_update)
        btn_layout.addWidget(btn_delete)
        btn_layout.addWidget(btn_clear)
        btn_layout.addWidget(btn_refresh)

        layout.addWidget(self.table)
        layout.addWidget(form_group)
        layout.addLayout(btn_layout)
        self.setLayout(layout)
        self.refresh_table()

    def refresh_table(self):
        try:
            col_names, rows = self.db.fetch_table(self.table_name)
            self.table.setColumnCount(len(col_names))
            self.table.setHorizontalHeaderLabels(col_names)
            self.table.setRowCount(len(rows))
            for i, row in enumerate(rows):
                for j, val in enumerate(row):
                    self.table.setItem(i, j, QTableWidgetItem(str(val)))
            self.table.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def on_row_selected(self, item):
        row = item.row()
        self.current_id = int(self.table.item(row, 0).text())
        for j, col in enumerate(self.columns):
            val = self.table.item(row, j).text()
            self.inputs[col].setText(val)

    def clear_form(self):
        self.current_id = None
        for line in self.inputs.values():
            line.clear()

    def get_params_from_form(self):
        params = []
        for col in self.columns:
            if col == self.id_column:
                continue
            text = self.inputs[col].text().strip()
            if not text:
                params.append(None)
            else:
                # Обработка дат
                if col.upper() in ('START_DATE', 'DATEE'):
                    try:
                        # Пробуем распарсить "YYYY-MM-DD" или "YYYY-MM-DD HH:MI:SS"
                        if ' ' in text:
                            dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
                        else:
                            dt = datetime.strptime(text, "%Y-%m-%d")
                        params.append(dt)
                    except ValueError:
                        params.append(text)  # fallback
                else:
                    params.append(text)
        return params

    def insert_record(self):
        try:
            proc_name = f"CRUD_PKG.INSERT_{self.table_name}"
            id_val = self.inputs[self.id_column].text().strip()
            if not id_val:
                QMessageBox.warning(self, "Ошибка", "Введите ID")
                return
            params = self.get_params_from_form()
            params.insert(0, id_val)
            self.db.execute_proc(proc_name, params)
            QMessageBox.information(self, "Успех", "Запись добавлена")
            self.refresh_table()
            self.clear_form()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def update_record(self):
        if self.current_id is None:
            QMessageBox.warning(self, "Ошибка", "Выберите запись для обновления")
            return
        try:
            proc_name = f"CRUD_PKG.UPDATE_{self.table_name}"
            params = self.get_params_from_form()
            params.insert(0, str(self.current_id))
            self.db.execute_proc(proc_name, params)
            QMessageBox.information(self, "Успех", "Запись обновлена")
            self.refresh_table()
            self.clear_form()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def delete_record(self):
        if self.current_id is None:
            QMessageBox.warning(self, "Ошибка", "Выберите запись для удаления")
            return
        reply = QMessageBox.question(self, "Подтверждение", "Удалить запись?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                proc_name = f"CRUD_PKG.DELETE_{self.table_name}"
                self.db.execute_proc(proc_name, [str(self.current_id)])
                QMessageBox.information(self, "Успех", "Запись удалена")
                self.refresh_table()
                self.clear_form()
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", str(e))


#Вкладка лога
class LogWidget(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Дата с:"))
        self.date_from = QDateTimeEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDateTime(QDateTime.currentDateTime().addDays(-30))
        filter_layout.addWidget(self.date_from)

        filter_layout.addWidget(QLabel("по:"))
        self.date_to = QDateTimeEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDateTime(QDateTime.currentDateTime())
        filter_layout.addWidget(self.date_to)

        filter_layout.addWidget(QLabel("Тип операции:"))
        self.op_combo = QComboBox()
        self.op_combo.addItem("Все", "")
        self.op_combo.addItem("INSERT", "INSERT")
        self.op_combo.addItem("UPDATE", "UPDATE")
        self.op_combo.addItem("DELETE", "DELETE")
        filter_layout.addWidget(self.op_combo)

        btn_filter = QPushButton("Применить фильтр")
        btn_filter.clicked.connect(self.load_log)
        filter_layout.addWidget(btn_filter)
        layout.addLayout(filter_layout)

        self.log_table = QTableWidget()
        self.log_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.log_table)

        btn_undo = QPushButton("Отменить выбранную операцию")
        btn_undo.clicked.connect(self.undo_operation)
        layout.addWidget(btn_undo)

        self.setLayout(layout)
        self.load_log()

    def load_log(self):
        try:
            start = self.date_from.dateTime().toPyDateTime()
            end = self.date_to.dateTime().toPyDateTime()
            op = self.op_combo.currentData()

            cursor = self.db.get_refcursor("LOG_PKG.VIEW_LOG",
                                           [start if start else None,
                                            end if end else None,
                                            op if op else None])
            rows = cursor.fetchall()
            if rows:
                col_names = [desc[0] for desc in cursor.description]
                self.log_table.setColumnCount(len(col_names))
                self.log_table.setHorizontalHeaderLabels(col_names)
                self.log_table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    for j, val in enumerate(row):
                        self.log_table.setItem(i, j, QTableWidgetItem(str(val)))
                self.log_table.resizeColumnsToContents()
            cursor.close()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))

    def undo_operation(self):
        selected = self.log_table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "Ошибка", "Выберите операцию для отмены")
            return
        log_id = self.log_table.item(selected, 0).text()
        reply = QMessageBox.question(self, "Подтверждение", f"Отменить операцию ID {log_id}?",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                self.db.execute_proc("LOG_PKG.UNDO_OPERATION", [log_id])
                QMessageBox.information(self, "Успех", "Операция отменена")
                self.load_log()
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", str(e))


#Вкладка сводного отчёта
class ReportWidget(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        flags_group = QGroupBox("Сортировка")
        flags_layout = QHBoxLayout()
        self.cb1 = QCheckBox("По названию сущности (флаг 1)")
        self.cb2 = QCheckBox("По типу операции (флаг 2)")
        self.cb3 = QCheckBox("По количеству (флаг 3)")
        flags_layout.addWidget(self.cb1)
        flags_layout.addWidget(self.cb2)
        flags_layout.addWidget(self.cb3)
        flags_group.setLayout(flags_layout)
        layout.addWidget(flags_group)

        btn_build = QPushButton("Построить отчёт")
        btn_build.clicked.connect(self.build_report)
        layout.addWidget(btn_build)

        self.report_table = QTableWidget()
        layout.addWidget(self.report_table)
        self.setLayout(layout)

    def build_report(self):
        try:
            flag1 = self.cb1.isChecked()
            flag2 = self.cb2.isChecked()
            flag3 = self.cb3.isChecked()

            sql = """
                  SELECT table_name AS Сущность,
                         operation  AS Тип_операции,
                         COUNT(*)   AS Количество
                  FROM ACTION_LOG
                  GROUP BY table_name, operation \
                  """
            with self.db.conn.cursor() as cursor:
                cursor.execute(sql)
                rows = cursor.fetchall()
                col_names = [desc[0] for desc in cursor.description]

                if flag3:
                    rows.sort(key=lambda x: x[2], reverse=True)  # по количеству (убывание)
                if flag2:
                    rows.sort(key=lambda x: x[1])  # по типу операции
                if flag1:
                    rows.sort(key=lambda x: x[0])  # по названию сущности

                self.report_table.setColumnCount(len(col_names))
                self.report_table.setHorizontalHeaderLabels(col_names)
                self.report_table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    for j, val in enumerate(row):
                        self.report_table.setItem(i, j, QTableWidgetItem(str(val)))
                self.report_table.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", str(e))


#Главное окно
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Управление БД ВУЗа")
        self.resize(1000, 600)

        self.db = DBManager()
        if not self.db.conn:
            sys.exit(1)

        tabs = QTabWidget()

        # Студенты
        student_cols = ["ID", "Last_name", "First_name", "Sex", "Group_name",
                        "Age", "Amount_of_scholarship", "Department_ID", "Start_date"]
        self.student_widget = EntityWidget(self.db, "STUDENT", student_cols)
        tabs.addTab(self.student_widget, "Студенты")

        # Преподаватели
        lecturer_cols = ["ID", "Last_name", "First_name", "Department_ID",
                         "Start_date", "Scient_degree", "Sex", "Age", "Academic_status"]
        self.lecturer_widget = EntityWidget(self.db, "LECTURER", lecturer_cols)
        tabs.addTab(self.lecturer_widget, "Преподаватели")

        # Дипломные работы
        diploma_cols = ["ID", "Student_ID", "Lecturer_ID", "Name", "Datee"]
        self.diploma_widget = EntityWidget(self.db, "DIPLOMA_THESIS", diploma_cols)
        tabs.addTab(self.diploma_widget, "Дипломные работы")

        # Лог
        self.log_widget = LogWidget(self.db)
        tabs.addTab(self.log_widget, "Журнал действий")

        # Отчёт
        self.report_widget = ReportWidget(self.db)
        tabs.addTab(self.report_widget, "Сводный отчёт")

        self.setCentralWidget(tabs)


#Запуск
if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())