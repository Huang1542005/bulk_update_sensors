# Facilitybot Automatic Sensor Importer

Automation tool for extracting sensors from input Excel file (`sensors_data.xlsx`) and automatically importing them into **Facilitybot MQTT Integrations** via **Playwright**.

## One Punggol workbook

| Facilitybot field | Excel column |
| --- | --- |
| Sensor Name | Device Name |
| MQTT Topic | Feedback URL / Sensor MQTT Topic |

Each populated row maps to one sensor. Leave the other form fields blank.
Use `--file` to select the workbook and `--validate` to generate the CSVs.

```powershell
python main.py --validate --file "D:\Download\One_Punggol_Device_Access_Completed.xlsx"
```

Use the same `--file` path with `--dry-run` to preview the form or `--run` to start the batch import.

---

## 🎯 Optimized Architecture:

- **17 Hardware Devices (MQTT Topics)** corresponding to 51 sensors/ports:
  - 4 previously existing devices are automatically **skipped**.
  - **13 new valid devices** (total 42 parameters) ready for automatic import.
- **Sensor Name (Option A)**: Strips zone/channel suffixes into a standardized general device name (e.g., `SG-NEA-MarketStreet-UC300-WaterLeak-L2`, `SG-NEA-Tiong Bahru-UC300-WaterLeak`...).
- **Multi-parameter Mechanism**: Automatically clicks the `+ Add Parameter` button corresponding to each device's port count (from 1 to 8 parameters) and accurately fills each port (`gpio_in_X`, `c_X`...).
- **Audit & Resume Mechanism**: Automatically logs results to `import_results.csv`. Upon interruption, re-running the script automatically detects and skips already completed devices.

---

## 🛠️ Usage Instructions:

### 1. Preview list of 17 devices:
```bash
python main.py --preview
```

### 2. Validate data and export CSVs:
```bash
python main.py --validate
```

### 3. Visual test run (Dry-run):
```bash
python main.py --dry-run
```
*The browser opens, fills the first device (`SG-NEA-MarketStreet-UC300-WaterLeak-L2`), clicks `+ Add Parameter` to add all 4 ports, pauses 3 seconds for visual verification on screen, then automatically closes the modal WITHOUT clicking Submit.*

### 4. Run automatic batch import for all ready devices:
```bash
python main.py --run
```
*The script iterates through each device, fills all parameters, clicks Submit to save to Facilitybot, and updates progress in `import_results.csv`.*

---

### 5. 🔍 Audit & Add Parameter (`h2s`) with Sensor Label Filter:

Quy trình tự động hóa:
1. Mở trang Sensors trên Facilitybot.
2. Tự động click vào phễu lọc **"Filter by Sensor Labels"** $\rightarrow$ chọn nhãn `amonia` $\rightarrow$ bấm **OK**.
3. Duyệt toàn bộ danh sách sensors sau khi đã lọc (qua tất cả các trang phân trang):
   - Nếu sensor **đã có `h2s`**: Bỏ qua (*pass*).
   - Nếu sensor **chưa có `h2s`**: Bấm `+ Add Parameter`, điền `h2s` và bấm `Save` lưu lại.

**Chạy thử nghiệm an toàn (Dry-run - không lưu):**
```bash
python main.py --update-h2s --dry-run
```
*(Mở browser, tự lọc `amonia`, kiểm tra 2 sensor đầu tiên, điền `h2s` thử nghiệm rồi tự động đóng form không bấm Save).*

**Chạy tự động cập nhật thật toàn bộ sensors thuộc label `amonia`:**
```bash
python main.py --update-h2s --run
```
*(Kết quả kiểm tra và cập nhật sẽ được lưu vào file `audit_h2s_results.csv`).*

*(Tuỳ chọn: Nếu muốn lọc label khác, bạn có thể truyền `--filter-label <tên_label>`)*

---

## 🧪 Testing:
```bash
python -m unittest discover tests -v
```
