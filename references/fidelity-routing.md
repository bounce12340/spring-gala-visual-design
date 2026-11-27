# 高擬真重現與私有原圖重用（v2.2）
先辨識任務：重取同一張成品、原圖局部改字、同系列新圖、全新設計。禁止混淆「原檔重用」與「重新生成」。若原圖已存在且需求完全相同，核對完整內容契約、來源 SHA-256、版型版本及尺寸後，可直接交付相同原檔，明示是原檔重用，不宣稱新生成。歷史 reference 與 approved master 分開；候選只允許明確預覽，不得冒稱核准。改字優先真分層母版；只有扁平 PNG 時，需先準備經目視確認的精確局部補丁（clean plate／字形／完整合成區域），不得以任意生成圖片重畫其他區域。
使用選用工具 replay-master.py 時，私有 manifest 需含 template、revision、status、approval_evidence、source、sha256、size、fields、editable（欄位至矩形安全盒 [x,y,width,height]）。request 要有相同 template/revision、完整 fields；候選需 allow_candidate=true；修改需 patches 逐欄含 path、sha256、source_sha256、old、new。工具只接受相符的 PNG、SHA、欄位及安全盒；相同需求以 byte identity 驗證原檔重用；修改驗證盒外 RGBA 像素完全一致。它不會辨識補丁文字、驗證批准真偽或評分美感；必須實際目視核對及執行 G1–G3。私有素材及實際年會資訊一律留在授權工作區，公開測試使用合成虛構圖。
無原圖或需要新圖時，優先使用可編輯分層母版及原創立體素材。提高擬真度的方法為材質、陰影、金邊、厚度與適當高光，而非增加裝飾。設計模式與參考圖優先於新春名稱。若原圖有後來否定的裝飾，不能把重用當作忽略新指令的理由。
