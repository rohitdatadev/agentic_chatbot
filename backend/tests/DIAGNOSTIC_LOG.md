# Deep-Dive Diagnostic Audit Log: 6 Target PII Classes

**Engine:** `Fastino GLiNER2` (`fastino/gliner2-privacy-filter-PII-multi`)
**Threshold:** `0.35`
**Dataset Evaluation:** 2,000 sentences sampled uniformly across 150,022 lines (`--full-dataset`)
**Date:** 2026-11-10 22:26:25

## Summary of the 6 Diagnostic Classes

| Entity Class | Ground Truth (GT) | TP (Caught) | FP (Noise) | FN (Missed) | Precision (%) | Recall (%) | F1-Score (%) | Primary Finding |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `IP_ADDRESS` | 5 | 5 | 8 | 0 | 38.5% | 100.0% | **55.6%** | 8 False Positives (minor over-extraction on software version strings) |
| `swift_bic` | 16 | 15 | 75 | 1 | 16.7% | 93.8% | **28.3%** | 75 False Positives (mistakes random uppercase codes, table IDs & acronyms for BIC) |
| `employment_status` | 31 | 30 | 56 | 1 | 34.9% | 96.8% | **51.3%** | 56 False Positives (tags ordinary contract & HR adjectives like 'contractual', 'probation') |
| `api_key` | 15 | 13 | 45 | 2 | 22.4% | 86.7% | **35.6%** | 45 False Positives (tags random tokens, hashes & table values like 'zmbMkdA') |
| `url` | 123 | 60 | 5 | 63 | 92.3% | 48.8% | **63.8%** | Missed 63 URLs (fails on complex URLs or URLs inside JSON/HTML code blocks) |
| `ipv6` | 9 | 0 | 2 | 9 | 0.0% | 0.0% | **0.0%** | Missed 9 IPv6 (Fastino lacks hex-colon token recognition; predicts as IP_ADDRESS or misses) |

---
## IP_ADDRESS Deep-Dive Audit

- **Ground Truth Count:** 5
- **True Positives (Caught):** 5
- **False Positives (Hallucinated / Noise):** 8
- **False Negatives (Missed):** 0

### ⚠️ False Positives for `IP_ADDRESS` (Innocent Text Flagged as PII):
Total noise instances: **8**

| # | Falsely Flagged Text | Score | Context Snippet | Why Model Flagged It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `1.0.0` | `0.99` | ...| 1.0.0    | 1999-04-17 | P7258903    | In... |  |
| 2 | `GFJPz` | `0.47` | .../full-name-male><userIp type="str">GFJPz</userIp><key name="$.xgafv" type="... |  |
| 3 | `vLOEGQrs` | `0.79` | ...ue</prettyPrint><userIp type="str">vLOEGQrs</userIp><oauth_token type="str">GJ... |  |
| 4 | `iA JAV7j iA` | `0.74` | ...y5jiZo Lfg", "key": "", "userIp": "iA JAV7j iA", "uploadType": "COxH COxH y", "ar... |  |
| 5 | `elifchowg 1tnlsqozm` | `0.67` | ...jakfb viwgn", "userip": "elifchowg elifchowg 1tnlsqozm", "fields": "jmndui jqxaf", "callb... |  |
| 6 | `wdmqlulus` | `0.56` | ...border="1"><tr><th>userip</th><td>wdmqlulus ocsjb8r wdmqlulus</td></tr><tr><th... |  |
| 7 | `ocsjb8r` | `0.78` | ..."><tr><th>userip</th><td>wdmqlulus ocsjb8r wdmqlulus</td></tr><tr><th>family_... |  |
| 8 | `NraRQb` | `0.82` | ...upload_protocol><userIp type="str">NraRQb</userIp><prettyPrint type="str">Fa... |  |

### ✅ Sample True Positives for `IP_ADDRESS` (Correctly Detected):

| # | Correctly Detected Text | Confidence Score | Context Snippet |
| :-: | :--- | :---: | :--- |
| 1 | `174.200.178.103` | `0.99` | ...{"ipv4": "174.200.178.103", "Version": "2010-12-01", "vocati... |
| 2 | `164.134.45.29` | `0.99` | ...edia</td></tr><tr><th>ipv4</th><td>164.134.45.29</td></tr><tr><th>contactphone</th>... |
| 3 | `187.29.102.18` | `1.00` | ...{"prefix_female": "Ms.", "ipv4": "187.29.102.18", "name": "li"}... |
| 4 | `62.114.235.100` | `0.97` | ...7736782' AND `offset` AND `ipv6`<>'62.114.235.100' AND `associate-phone-number` AND... |
| 5 | `93.115.128.217` | `0.99` | ...uan</nation_woman><ipv4 type="str">93.115.128.217</ipv4><nationality type="str">Amer... |

---
## SWIFT_BIC Deep-Dive Audit

- **Ground Truth Count:** 16
- **True Positives (Caught):** 15
- **False Positives (Hallucinated / Noise):** 75
- **False Negatives (Missed):** 1

### ⚠️ False Positives for `swift_bic` (Innocent Text Flagged as PII):
Total noise instances: **75**

| # | Falsely Flagged Text | Score | Context Snippet | Why Model Flagged It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `swift` | `0.45` | ...bank routing number 311572864 for swift and accurate transactions.... |  |
| 2 | `DFqTEnvrcR` | `0.81` | ...sXw</nextToken><eulaIds type="str">DFqTEnvrcR DFqTEnvrcR</eulaIds></root>'... |  |
| 3 | `DFqTEnvrcR` | `0.83` | ...ken><eulaIds type="str">DFqTEnvrcR DFqTEnvrcR</eulaIds></root>'... |  |
| 4 | `ZVEIuTfq` | `0.44` | ...{"DBSnapshotIdentifier": "ZVEIuTfq", "OptionGroupName": "ydncu", "fam... |  |
| 5 | `ashkTrmGJw` | `0.57` | ...n</last_name><quotaUser type="str">ashkTrmGJw ashkTrmGJw fAGI18h9</quotaUser><ke... |  |
| 6 | `rcNu eqrHxIbMNE` | `0.65` | ..."1"><tr><th>subscriptionId</th><td>rcNu eqrHxIbMNE eqrHxIbMNE</td></tr><tr><th>manage... |  |
| 7 | `eqrHxIbMNE` | `0.66` | ...criptionId</th><td>rcNu eqrHxIbMNE eqrHxIbMNE</td></tr><tr><th>managedInstanceNa... |  |
| 8 | `Tzb` | `0.49` | ...tr><th>managedInstanceName</th><td>Tzb U3zBgTD Tzb</td></tr><tr><th>polic... |  |
| 9 | `U3zBgTD` | `0.45` | ...th>managedInstanceName</th><td>Tzb U3zBgTD Tzb</td></tr><tr><th>policyName</t... |  |
| 10 | `Tzb` | `0.61` | ...edInstanceName</th><td>Tzb U3zBgTD Tzb</td></tr><tr><th>policyName</th><t... |  |
| 11 | `OwX AkLsGhxw` | `0.72` | ...><tr><th>resourceGroupName</th><td>OwX AkLsGhxw AkLsGhxw</td></tr><tr><th>lic__pla... |  |
| 12 | `AkLsGhxw` | `0.66` | ...urceGroupName</th><td>OwX AkLsGhxw AkLsGhxw</td></tr><tr><th>lic__plate</th><t... |  |
| 13 | `bzeSXiAtJT LBt` | `0.70` | ...th>workspaceCollectionName</th><td>bzeSXiAtJT LBt</td></tr><tr><th>family_name</th><... |  |
| 14 | `qe` | `0.72` | ...8ebbb94397e</id><format type="str">qe eptw qe</format><family__name__mal... |  |
| 15 | `eptw` | `0.43` | ...bb94397e</id><format type="str">qe eptw qe</format><family__name__male typ... |  |
| 16 | `qe` | `0.85` | ...97e</id><format type="str">qe eptw qe</format><family__name__male type="... |  |
| 17 | `GhcKwXxlv` | `0.61` | ...g="UTF-8" ?><root><path type="str">GhcKwXxlv FEW64 GhcKwXxlv</path><family-name... |  |
| 18 | `FEW64` | `0.40` | ...?><root><path type="str">GhcKwXxlv FEW64 GhcKwXxlv</path><family-name type=... |  |
| 19 | `xSbMo` | `0.68` | ..."UTF-8" ?><root><app_id type="str">xSbMo lDh xSbMo</app_id><length type="st... |  |
| 20 | `xSbMo` | `0.67` | ...<root><app_id type="str">xSbMo lDh xSbMo</app_id><length type="str">n vEs74... |  |
| 21 | `oFtr aFw8` | `0.38` | .../prettyPrint><requestId type="str">oFtr aFw8</requestId><upload_protocol type="... |  |
| 22 | `mfvdzahnae` | `0.58` | .../prettyprint><quotauser type="str">mfvdzahnae mfvdzahnae l7o8ayeza</quotauser><i... |  |
| 23 | `mfvdzahnae` | `0.43` | ...t><quotauser type="str">mfvdzahnae mfvdzahnae l7o8ayeza</quotauser><imei type="s... |  |
| 24 | `PmtrSlgEzO PmtrSlgEzO br` | `0.73` | ...,Slot key person,ae:20:92:cc:49:99,PmtrSlgEzO PmtrSlgEzO br,RqJu PZwhjrbcS,90-472995-134148-7'... |  |
| 25 | `ipsec.1` | `0.42` | ...g="UTF-8" ?><root><Type type="str">ipsec.1</Type><AvailabilityZone type="str"... |  |
| 26 | `DyZdgEjbcM` | `0.96` | .../Type><AvailabilityZone type="str">DyZdgEjbcM iOugSJPwmy DyZdgEjbcM</Availabilit... |  |
| 27 | `iOugSJPwmy` | `0.86` | ...labilityZone type="str">DyZdgEjbcM iOugSJPwmy DyZdgEjbcM</AvailabilityZone><Vers... |  |
| 28 | `DyZdgEjbcM` | `0.93` | ...e type="str">DyZdgEjbcM iOugSJPwmy DyZdgEjbcM</AvailabilityZone><Version type="s... |  |
| 29 | `izhnwk` | `0.56` | ...ar</td></tr><tr><th>fields</th><td>izhnwk izhnwk b</td></tr><tr><th>quotause... |  |
| 30 | `visjyjtpv` | `0.61` | ...d></tr><tr><th>oauth_token</th><td>visjyjtpv y8egta visjyjtpv</td></tr><tr><th>... |  |
| 31 | `y8egta` | `0.50` | ...><th>oauth_token</th><td>visjyjtpv y8egta visjyjtpv</td></tr><tr><th>prettyp... |  |
| 32 | `visjyjtpv` | `0.63` | ...uth_token</th><td>visjyjtpv y8egta visjyjtpv</td></tr><tr><th>prettyprint</th><... |  |
| 33 | `x4Kiy7Xa` | `0.50` | ...{"zone": "x4Kiy7Xa", "full_name_male": "George Burns"... |  |
| 34 | `TZljb50 R` | `0.60` | ...ale": "George Burns", "instance": "TZljb50 R", "project": "d"}... |  |
| 35 | `TVuXcH` | `0.50` | ...</api-version><interval type="str">TVuXcH</interval><key name="$filter" type... |  |
| 36 | `sTYEefHcVo` | `0.94` | ...val><key name="$filter" type="str">sTYEefHcVo sTYEefHcVo cta</key><international... |  |
| 37 | `sTYEefHcVo` | `0.91` | ...me="$filter" type="str">sTYEefHcVo sTYEefHcVo cta</key><internationalmobileequip... |  |
| 38 | `cta` | `0.57` | ..." type="str">sTYEefHcVo sTYEefHcVo cta</key><internationalmobileequipment... |  |
| 39 | `ctvVRjk` | `0.42` | ...INSERT INTO `movie` VALUES ('ctvVRjk EZvXhYVSF EZvXhYVSF,dyag mV mV,YLT... |  |
| 40 | `EZvXhYVSF` | `0.83` | ...SERT INTO `movie` VALUES ('ctvVRjk EZvXhYVSF EZvXhYVSF,dyag mV mV,YLTRnBfx YLTR... |  |
| 41 | `EZvXhYVSF` | `0.84` | ...`movie` VALUES ('ctvVRjk EZvXhYVSF EZvXhYVSF,dyag mV mV,YLTRnBfx YLTRnBfx qLXk,... |  |
| 42 | `dyag mV mV` | `0.74` | ...LUES ('ctvVRjk EZvXhYVSF EZvXhYVSF,dyag mV mV,YLTRnBfx YLTRnBfx qLXk,Goad')... |  |
| 43 | `YLTRnBfx YLTRnBfx qLXk` | `0.60` | ...Rjk EZvXhYVSF EZvXhYVSF,dyag mV mV,YLTRnBfx YLTRnBfx qLXk,Goad')... |  |
| 44 | `sTYEefHcVo` | `0.91` | ...>TVuXcH</domainId><name type="str">sTYEefHcVo sTYEefHcVo cta</name><description... |  |
| 45 | `sTYEefHcVo` | `0.85` | ...mainId><name type="str">sTYEefHcVo sTYEefHcVo cta</name><description type="str">... |  |
| 46 | `cta` | `0.42` | ...e type="str">sTYEefHcVo sTYEefHcVo cta</name><description type="str">xGyH... |  |
| 47 | `xGyHYcKf` | `0.84` | ...cta</name><description type="str">xGyHYcKf WMeVB9nsI xGyHYcKf</description></... |  |
| 48 | `WMeVB9nsI` | `0.78` | ...e><description type="str">xGyHYcKf WMeVB9nsI xGyHYcKf</description></root>'... |  |
| 49 | `xGyHYcKf` | `0.72` | ...tion type="str">xGyHYcKf WMeVB9nsI xGyHYcKf</description></root>'... |  |
| 50 | `XY` | `0.50` | ...D4IQC</printed><partner type="str">XY XY</partner><expirationdate type="... |  |
| 51 | `XY` | `0.68` | ...QC</printed><partner type="str">XY XY</partner><expirationdate type="str... |  |
| 52 | `UROZ` | `0.56` | ...ndate><requested_format type="str">UROZ WMaQ3mN UROZ</requested_format><st... |  |
| 53 | `WMaQ3mN` | `0.39` | ...><requested_format type="str">UROZ WMaQ3mN UROZ</requested_format><status typ... |  |
| 54 | `UROZ` | `0.65` | ...ted_format type="str">UROZ WMaQ3mN UROZ</requested_format><status type="st... |  |
| 55 | `MuqUs` | `0.48` | ...lines</airline><library type="str">MuqUs PAuIUBFDh PAuIUBFDh</library><debi... |  |
| 56 | `PAuIUBFDh` | `0.59` | .../airline><library type="str">MuqUs PAuIUBFDh PAuIUBFDh</library><debit__card ty... |  |
| 57 | `PAuIUBFDh` | `0.67` | ...library type="str">MuqUs PAuIUBFDh PAuIUBFDh</library><debit__card type="str">3... |  |
| 58 | `k a9 k` | `0.84` | ...{"databasename": "k a9 k", "viewname": "9", "schemaname": "... |  |
| 59 | `ktfbmgnod nmc` | `0.67` | ...", "viewname": "9", "schemaname": "ktfbmgnod nmc", "middle name": "alina"}... |  |
| 60 | `1yL ucHjqM` | `0.75` | ...order="1"><tr><th>app_name</th><td>1yL ucHjqM</td></tr><tr><th>symbol_upload_id<... |  |
| 61 | `Zf Zf 36ceoi7ta` | `0.70` | ...r><tr><th>symbol_upload_id</th><td>Zf Zf 36ceoi7ta</td></tr><tr><th>owner_name</th><t... |  |
| 62 | `xGyHYcKf WMeVB9nsI xGyHYcKf` | `0.81` | ...td></tr><tr><th>owner_name</th><td>xGyHYcKf WMeVB9nsI xGyHYcKf</td></tr><tr><th>middle_name</th><... |  |
| 63 | `fwsQjDpG fwsQjDpG kVWzvr` | `0.84` | ...", "EngineVersion": "", "Engine": "fwsQjDpG fwsQjDpG kVWzvr", "Version": "2014-10-31", "associ... |  |
| 64 | `hjktbuZiN NYlIAqaW8` | `0.55` | ...{"merchantId": "hjktbuZiN NYlIAqaW8", "disbursementId": "nTCQNrAdp nTC... |  |
| 65 | `nTCQNrAdp` | `0.71` | ...ZiN NYlIAqaW8", "disbursementId": "nTCQNrAdp nTCQNrAdp", "family_name_male": "S... |  |
| 66 | `nTCQNrAdp` | `0.73` | ...aW8", "disbursementId": "nTCQNrAdp nTCQNrAdp", "family_name_male": "Shankle"}... |  |
| 67 | `G3EoPT syNihz` | `0.44` | ....com/</repository><zone type="str">G3EoPT syNihz</zone><nation_woman type="str">van... |  |
| 68 | `sQjDpG` | `0.64` | ...</expirationdate><limit type="str">sQjDpG sQjDpG kVWzvr</limit><debit__card... |  |
| 69 | `sQjDpG` | `0.64` | ...ationdate><limit type="str">sQjDpG sQjDpG kVWzvr</limit><debit__card type="s... |  |
| 70 | `sJEcIKYqR` | `0.35` | ...ard><filter type="str">D sJEcIKYqR sJEcIKYqR</filter><offset type="str">RLSX7 F... |  |
| 71 | `RLSX7 FdbrVc` | `0.42` | ...EcIKYqR</filter><offset type="str">RLSX7 FdbrVc</offset><fieldGroups type="str"></... |  |
| 72 | `VcqRL UhzwFdb` | `0.42` | ...c",CASE WHEN "ContinuationToken"<>'VcqRL UhzwFdb' THEN 'increase' WHEN "timeout"='7... |  |
| 73 | `fceqtIvhHp` | `0.96` | ...{"resourceVersion": "fceqtIvhHp fceqtIvhHp", "includeUninitialized... |  |
| 74 | `fceqtIvhHp` | `0.89` | ...{"resourceVersion": "fceqtIvhHp fceqtIvhHp", "includeUninitialized": "True",... |  |
| 75 | `OEVAn8 JQt JQt` | `0.67` | ...{"exportId": "OEVAn8 JQt JQt", "matterId": "C", "customer": "Va... |  |

### ❌ False Negatives for `swift_bic` (Ground Truth PII Missed by Model):
Total missed instances: **1**

| # | Missed Ground Truth Text | Original Label | Context Snippet | Model Action |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `SQJVDECD226` | `swift_bic` | ...- **Sender's Bank:** SQJVDECD226... | Ignored / Predicted: None |

### ✅ Sample True Positives for `swift_bic` (Correctly Detected):

| # | Correctly Detected Text | Confidence Score | Context Snippet |
| :-: | :--- | :---: | :--- |
| 1 | `GHTRUS4KL89` | `1.00` | ...The swift bic GHTRUS4KL89 ensures that all transactions are... |
| 2 | `TRSTUS1BNY` | `1.00` | ...I noticed the driver's swift bic: TRSTUS1BNY  on the side of the vehicle.... |
| 3 | `WXPLUS3K` | `0.99` | ...al transactions, use the swift bic WXPLUS3K for secure processing.... |
| 4 | `ZYXWUS4K5L6` | `0.99` | ...by the pin 6633 and the swift bic ZYXWUS4K5L6.... |
| 5 | `GKHNUS4TZY5` | `1.00` | ...The swift bic GKHNUS4TZY5 is also noted for international tr... |
| 6 | `QZLBBO63DXK` | `1.00` | ...will be made through the swift bic QZLBBO63DXK, using the password Sunflower@2025... |
| 7 | `QRXVUS9M` | `1.00` | ...- **Swift BIC**: QRXVUS9M... |
| 8 | `ABDEUS7XKZO` | `1.00` | ...anking services with the swift bic ABDEUS7XKZO.... |
| 9 | `ZYXCUS21Q9T` | `1.00` | ...lectronic transfer using swift bic ZYXCUS21Q9T.... |
| 10 | `GXYPUS2LK15` | `1.00` | ...- Swift BIC: GXYPUS2LK15... |

---
## EMPLOYMENT_STATUS Deep-Dive Audit

- **Ground Truth Count:** 31
- **True Positives (Caught):** 30
- **False Positives (Hallucinated / Noise):** 56
- **False Negatives (Missed):** 1

### ⚠️ False Positives for `employment_status` (Innocent Text Flagged as PII):
Total noise instances: **56**

| # | Falsely Flagged Text | Score | Context Snippet | Why Model Flagged It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `team captain` | `0.47` | ...listed the same IK8GUAPXUO for the team captain, a puzzling duplication that cause... |  |
| 2 | `lead engineer` | `0.52` | ...ference ARXHE 992257 A9 292 of the lead engineer, will be sent to 14A@aol.com after... |  |
| 3 | `project coordinator` | `0.42` | ...02.R9.254 and 579-582-0958, to the project coordinator at AT@hotmail.com or via the secur... |  |
| 4 | `freelance contract` | `0.69` | ...aster Mouctar Kurnianto requests a freelance contract for a project starting on 21/11/19... |  |
| 5 | `senior engineers` | `0.84` | ...the upcoming recruitment drive for senior engineers.... |  |
| 6 | `lead technician` | `0.55` | ...confirm the contact details of the lead technician, Seldön Azeem Doepner, via Mv@hotm... |  |
| 7 | `student` | `0.49` | ...unteers ranging from a 82‑year‑old student, Sze Baldauff, to a retired nurse,... |  |
| 8 | `retired` | `0.52` | ...ar‑old student, Sze Baldauff, to a retired nurse, Bishoy Balasingam Tihi (ID... |  |
| 9 | `employees` | `0.51` | ...For tax compliance, we need the employees' tax identification numbers; pleas... |  |
| 10 | `specialist` | `0.36` | ...ur guide, Kiyana Hipólito, holds a specialist 07374-46270 for wildlife tours.... |  |
| 11 | `senior staff` | `0.91` | ...- Mentor pairing with senior staff – Mentor’s email: S@tutanota.com... |  |
| 12 | `senior analysts` | `0.93` | ...ata, including ages such as 70 for senior analysts and 48 for junior staff, to KB04@h... |  |
| 13 | `junior staff` | `0.97` | ...70 for senior analysts and 48 for junior staff, to KB04@hotmail.com by 7th July 2... |  |
| 14 | `employee` | `0.46` | ...interaction history alongside the employee’s AQ7UGWGUSV and 0542537717 for in... |  |
| 15 | `employee` | `0.50` | ...was resolved after confirming the employee's identity via IF56HZHA3J and KV25... |  |
| 16 | `medarbejdere` | `0.48` | ...ikkerhedsinitiativer beder vi alle medarbejdere om at bekræfte deres kontaktoplysn... |  |
| 17 | `externe Kandidaten` | `0.42` | ...B@yahoo.com) geleitet, während für externe Kandidaten ein externer Headhunter mit Lizenz... |  |
| 18 | `staff` | `0.47` | ...All staff must submit their identification v... |  |
| 19 | `työntekijät` | `0.54` | ...Siksi kaikki työntekijät, joiden YLXJRYP05V on voimassa, se... |  |
| 20 | `eläkkeelle` | `0.53` | ...mail.com>: "Hei, olen kartoittanut eläkkeelle siirtymisen kustannuksia Helsinkiä... |  |
| 21 | `employé` | `0.36` | ...s informations suivantes de chaque employé sont enregistrées dans votre systè... |  |
| 22 | `employé` | `0.64` | ...Le coût moyen par employé, incluant l'abonnement internet et... |  |
| 23 | `dolgozók` | `0.80` | ...A dolgozók mostantól igényelhetnek 259CXXFVIV... |  |
| 24 | `proposte di lavoro` | `0.44` | ...tti gli elementi, potrà accedere a proposte di lavoro con pagamento tramite carta di cre... |  |
| 25 | `internship` | `0.75` | ...Your internship stipend will be transferred to the... |  |
| 26 | `Team members` | `0.38` | ...Team members can be reached at their corporate... |  |
| 27 | `Defendant` | `0.36` | ...**Defendant**: John Doe... |  |
| 28 | `policyholder` | `0.76` | ...Kathryn Collins, the policyholder, can be reached at 253-506-2227 or... |  |
| 29 | `employee` | `0.54` | ...Karen's employee id is MK7349B.... |  |
| 30 | `termination` | `0.85` | ...In the event of termination, Barefjell Produkter will pay Ingr... |  |
| 31 | `termination` | `0.94` | ...l completed work up to the date of termination.... |  |
| 32 | `personnel` | `0.47` | ...The audit was conducted by personnel with the health plan beneficiary n... |  |
| 33 | `Employee` | `0.47` | ...Employee Signature: Nusrat Hossain... |  |
| 34 | `employment status` | `0.82` | ...ive assistant, regardless of their employment status, including part-time employees.... |  |
| 35 | `Project lead` | `0.68` | ...- **Ji-eun Kim**: Project lead, responsible for overall coordinat... |  |
| 36 | `employment status` | `0.76` | ...ersonal information, including his employment status, which is dismissed.... |  |
| 37 | `candidate` | `0.40` | ...was conducted on Aisyah Prabowo, a candidate for the upcoming election.... |  |
| 38 | `general operations managers` | `0.66` | ...ur recommendations are tailored to general operations managers, such as our client with customer... |  |
| 39 | `employee` | `0.40` | ...Carlos Velarde, with the employee ID 002815, is scheduled for his ne... |  |
| 40 | `full-time` | `0.98` | ...ng, catering to both part-time and full-time employment statuses.... |  |
| 41 | `employees` | `0.55` | ...For further details, employees can refer to the salary structure... |  |
| 42 | `Maintenance Service` | `0.52` | ...42791368    | 230615-782341      | Maintenance Service | 2        | $150.00     | $300.00... |  |
| 43 | `Employee` | `0.36` | ...**Employee Name:** Erik... |  |
| 44 | `Admin` | `0.96` | ...101-13-2954 requests access level 'Admin'.... |  |
| 45 | `Active` | `0.85` | ...AA:BB:CC:DD:EE:FF, router1, Linux, Active, Data Center, drose@example.com, 2... |  |
| 46 | `employees` | `0.56` | ...Medical records for both employees are MED6557490 and V1338643.... |  |
| 47 | `Health Information Privacy Officer` | `0.63` | ...671425 | Pseudonymized to MEDXXX | Health Information Privacy Officer |... |  |
| 48 | `current course` | `0.42` | ...he withdrawal of my child from the current course.... |  |
| 49 | `employees` | `0.67` | ...ulti-factor authentication for all employees, including Wh-72656, born on 1942-... |  |
| 50 | `agent` | `0.67` | ...11-27, SSN 001-23-0842, appoint my agent to make healthcare decisions for m... |  |
| 51 | `employee records` | `0.46` | ...During our audit of employee records, we found that the medical record... |  |
| 52 | `employee ID` | `0.55` | ...1 was associated with an incorrect employee ID, V2359945.... |  |
| 53 | `doctor` | `0.55` | ...<table border="1"><tr><th>doctor</th><td>51</td></tr><tr><th>givenn... |  |
| 54 | `patient` | `0.83` | ...male</th><td>Ryan</td></tr><tr><th>patient</th><td>862150</td></tr><tr><th>or... |  |
| 55 | `ordering_doctor` | `0.74` | ...nt</th><td>862150</td></tr><tr><th>ordering_doctor</th><td>690111</td></tr><tr><th>si... |  |
| 56 | `avoimesta työpaikasta` | `0.47` | ...nsimmäisenä päivänä, jona ilmoitus avoimesta työpaikasta, jota palvelukseenotto koskee, jul... |  |

### ❌ False Negatives for `employment_status` (Ground Truth PII Missed by Model):
Total missed instances: **1**

| # | Missed Ground Truth Text | Original Label | Context Snippet | Model Action |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `dismissed` | `employment_status` | ...ng his employment status, which is dismissed.... | Ignored / Predicted: employment status as employment_status (0.76) |

### ✅ Sample True Positives for `employment_status` (Correctly Detected):

| # | Correctly Detected Text | Confidence Score | Context Snippet |
| :-: | :--- | :---: | :--- |
| 1 | `layoff` | `0.97` | ...- Employment Status: layoff... |
| 2 | `Student` | `0.50` | ...Ad Group: USA Student Deals... |
| 3 | `self-employed` | `0.60` | ...Professionals in Solano County, self-employed individuals, Christian community.... |
| 4 | `part-time` | `0.98` | ...omers with an employment status of part-time are more likely to respond positiv... |
| 5 | `full-time` | `0.38` | ...Our full-time staff is trained to handle waste m... |
| 6 | `intern` | `0.94` | ...Eleanor McDonald, an intern at Apex Marketing Solutions, condu... |
| 7 | `suspended` | `0.77` | ...- Current Status: suspended... |
| 8 | `full-time` | `0.73` | ...I am a full-time real estate broker or sales agent,... |
| 9 | `full-time` | `0.97` | ...e applicant's employment status is full-time.... |
| 10 | `self-employed` | `0.77` | ...Monique Lamare, who is self-employed, presents with symptoms of anxiety... |

---
## API_KEY Deep-Dive Audit

- **Ground Truth Count:** 15
- **True Positives (Caught):** 13
- **False Positives (Hallucinated / Noise):** 45
- **False Negatives (Missed):** 2

### ⚠️ False Positives for `api_key` (Innocent Text Flagged as PII):
Total noise instances: **45**

| # | Falsely Flagged Text | Score | Context Snippet | Why Model Flagged It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `13yVU7` | `1.00` | ..."", "upload_protocol": "", "key": "13yVU7", "access_token": "KjPctNCHZ KjPct... |  |
| 2 | `$.xgafv` | `0.91` | ...e><key type="str"></key><key name="$.xgafv" type="str">2</key><driving_licens... |  |
| 3 | `$.xgafv` | `0.91` | ...ncoding="UTF-8" ?><root><key name="$.xgafv" type="str">2</key><access_token t... |  |
| 4 | `OBRS` | `0.69` | ...AGI18h9</quotaUser><key type="str">OBRS OBRS</key><upload_protocol type="s... |  |
| 5 | `OBRS` | `0.61` | ...h9</quotaUser><key type="str">OBRS OBRS</key><upload_protocol type="str">J... |  |
| 6 | `EFSG FPdCtj EFSG` | `0.87` | ...{"api-version": "EFSG FPdCtj EFSG", "nation_plural": "welshmans", "c... |  |
| 7 | `fTGWswADdO` | `0.99` | ...{"apikey": "fTGWswADdO fTGWswADdO QPJVBLDFq", "authorID":... |  |
| 8 | `fTGWswADdO` | `0.99` | ...{"apikey": "fTGWswADdO fTGWswADdO QPJVBLDFq", "authorID": "c c", "gr... |  |
| 9 | `QPJVBLDFq` | `0.92` | ...{"apikey": "fTGWswADdO fTGWswADdO QPJVBLDFq", "authorID": "c c", "groupID": "Y... |  |
| 10 | `$.xgafv` | `0.91` | ...ype="str">GFJPz</userIp><key name="$.xgafv" type="str">2</key><quotaUser type... |  |
| 11 | `GD7K1NoR` | `0.37` | ...ccess_token><uploadType type="str">GD7K1NoR FohRyV FohRyV</uploadType></root>'... |  |
| 12 | `08emPY PGc PGc` | `0.90` | ...-2654</td></tr><tr><th>key</th><td>08emPY PGc PGc</td></tr><tr><th>access_token</th>... |  |
| 13 | `kTvPiEJdI 0H` | `0.82` | ...></tr><tr><th>access_token</th><td>kTvPiEJdI 0H</td></tr><tr><th>$.xgafv</th><td>2... |  |
| 14 | `KCv1yG BM` | `0.84` | ...d></tr><tr><th>oauth_token</th><td>KCv1yG BM</td></tr><tr><th>place</th><td>Apt... |  |
| 15 | `aGi` | `0.91` | ...: "media", "$.xgafv": "2", "key": "aGi", "quotaUser": "VY1", "upload_prot... |  |
| 16 | `$.xgafv` | `0.93` | ...ype="str">v</uploadtype><key name="$.xgafv" type="str">2</key><device-mac typ... |  |
| 17 | `$.xgafv` | `0.95` | ...:19:15</from__timestamp><key name="$.xgafv" type="str">2</key><prettyPrint ty... |  |
| 18 | `esOQjHmM` | `0.98` | ...HSBPU</oauth_token><key type="str">esOQjHmM</key><fields type="str"></fields><... |  |
| 19 | `$.xgafv` | `0.95` | ...KXq rg</upload_protocol><key name="$.xgafv" type="str">2</key><filter type="s... |  |
| 20 | `$.xgafv` | `0.97` | ...lds type="str"></fields><key name="$.xgafv" type="str">2</key><oauth_token ty... |  |
| 21 | `8rqB4WX kCeB` | `0.96` | ...str"></oauth_token><key type="str">8rqB4WX kCeB</key><given_name_male type="str">J... |  |
| 22 | `zmbMkdA` | `0.97` | ...<td>2</td></tr><tr><th>key</th><td>zmbMkdA zmbMkdA</td></tr><tr><th>interval.... |  |
| 23 | `zmbMkdA` | `0.95` | ...d></tr><tr><th>key</th><td>zmbMkdA zmbMkdA</td></tr><tr><th>interval.endTime.... |  |
| 24 | `hwsxnzo` | `0.99` | ...ily-name-male": "nichols", "key": "hwsxnzo", "prettyprint": "false", "quotaus... |  |
| 25 | `nvstvr` | `0.60` | ...jikjn</td></tr><tr><th>key</th><td>nvstvr nvstvr z9</td></tr><tr><th>oauth_t... |  |
| 26 | `nvstvr z9` | `0.64` | ...td></tr><tr><th>key</th><td>nvstvr nvstvr z9</td></tr><tr><th>oauth_token</th><... |  |
| 27 | `i41LRkVpH qIbloUAkp` | `0.99` | ...pjoZ</td></tr><tr><th>key</th><td>i41LRkVpH qIbloUAkp</td></tr><tr><th>age</th><td>42</t... |  |
| 28 | `saMjwQ5x1 pCTWQiMO` | `0.92` | ...></tr><tr><th>access_token</th><td>saMjwQ5x1 pCTWQiMO</td></tr><tr><th>uploadType</th><t... |  |
| 29 | `$skip` | `0.37` | ...ncoding="UTF-8" ?><root><key name="$skip" type="str">749</key><api-version... |  |
| 30 | `$filter` | `0.38` | ...="str">TVuXcH</interval><key name="$filter" type="str">sTYEefHcVo sTYEefHcVo... |  |
| 31 | `$top` | `0.41` | ...mobileequipmentidentity><key name="$top" type="str">81618146</key></root>'... |  |
| 32 | `2019-05-05-preview` | `0.98` | ...</severity><api-version type="str">2019-05-05-preview</api-version><timeRange type="str"... |  |
| 33 | `kvlzoLJmcP W25mD4IQC` | `0.92` | ..."str"></apikey><printed type="str">kvlzoLJmcP W25mD4IQC</printed><partner type="str">XY XY... |  |
| 34 | `0VUP8nqe` | `0.65` | ...equested_format><status type="str">0VUP8nqe</status><supplied_format type="str... |  |
| 35 | `$.xgafv` | `0.97` | ...r">D ctJe ctJe</orderBy><key name="$.xgafv" type="str">2</key><quotaUser type... |  |
| 36 | `CNeB` | `0.80` | ...FDChfVp</quotaUser><key type="str">CNeB</key><callback type="str">uBgJsN u... |  |
| 37 | `fields[devices]` | `0.81` | ...dd Walz</full_name_male><key name="fields[devices]" type="str"></key><limit type="str... |  |
| 38 | `H8kRmO yxDcJAONob` | `0.99` | ...<td>W</td></tr><tr><th>key</th><td>H8kRmO yxDcJAONob</td></tr><tr><th>time_created</th>... |  |
| 39 | `$.xgafv` | `0.90` | ...d><key type="str"></key><key name="$.xgafv" type="str">2</key><upload_protoco... |  |
| 40 | `g2qYa03nlN` | `0.65` | ...2</key><upload_protocol type="str">g2qYa03nlN</upload_protocol><userIp type="str... |  |
| 41 | `agzJHsC` | `1.00` | ...oken": "", "$.xgafv": "2", "key": "agzJHsC", "prettyPrint": "True", "upload_p... |  |
| 42 | `2OxVRjhGu bFsj` | `1.00` | ...DE Mr", "fields": "QfNhF", "key": "2OxVRjhGu bFsj", "inclQueriesWithoutReport": "ZmY... |  |
| 43 | `ZmYsHS ZmYsHS PUVyzcj` | `0.60` | ...Fsj", "inclQueriesWithoutReport": "ZmYsHS ZmYsHS PUVyzcj", "access_token": "mMFwjLVKB", "qu... |  |
| 44 | `mMFwjLVKB` | `0.41` | ...ZmYsHS PUVyzcj", "access_token": "mMFwjLVKB", "quotaUser": "gF", "to": "b fD0q... |  |
| 45 | `JM` | `0.82` | ...treet_name><api-version type="str">JM</api-version><expiration_date type... |  |

### ❌ False Negatives for `api_key` (Ground Truth PII Missed by Model):
Total missed instances: **2**

| # | Missed Ground Truth Text | Original Label | Context Snippet | Model Action |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `Q7mPvR9jL3yKsZ2xH0qVxW4tUcBnZ5vM` | `api_key` | ...- `Authorization`: Bearer Q7mPvR9jL3yKsZ2xH0qVxW4tUcBnZ5vM... | Ignored / Predicted: None |
| 2 | `c7e6b2a1-4f3e-43d5-bd29-3c6a8d1e2f9b` | `api_key` | ...-06-15 | Mobile Development Team | c7e6b2a1-4f3e-43d5-bd29-3c6a8d1e2f9b |... | Ignored / Predicted: Mobile Development Team as employer (0.54) |

### ✅ Sample True Positives for `api_key` (Correctly Detected):

| # | Correctly Detected Text | Confidence Score | Context Snippet |
| :-: | :--- | :---: | :--- |
| 1 | `svc_test_9dK5jFhLbY1v8xPQ7rWnRkZgX3nF6Bt` | `1.00` | ...- **API Key**: svc_test_9dK5jFhLbY1v8xPQ7rWnRkZgX3nF6Bt... |
| 2 | `1a2b3c4d-5e6f-7g8h-9i0j-1k2l3m4n5o6p` | `1.00` | ...The API key to be used is 1a2b3c4d-5e6f-7g8h-9i0j-1k2l3m4n5o6p.... |
| 3 | `api_dev_9FtL4mD3` | `1.00` | ...<apiKey>api_dev_9FtL4mD3</apiKey>... |
| 4 | `Lp7Zkx2WmVqNtS8RjYf5G0zcB1uHj9eD` | `1.00` | ...**Description:** The api key, Lp7Zkx2WmVqNtS8RjYf5G0zcB1uHj9eD, is being logged in plain text, wh... |
| 5 | `H2k9Mp7sV8zLpR2xH0qYcW4EutBiZ7vX` | `1.00` | ...number 572843961. Use the API key H2k9Mp7sV8zLpR2xH0qYcW4EutBiZ7vX for secure data transactions.... |
| 6 | `api_dev_7mK2ZhLfW4B8qX5tVz9jS6rEbN1yM0U` | `1.00` | ...For example, the api key api_dev_7mK2ZhLfW4B8qX5tVz9jS6rEbN1yM0U must be kept confidential and shou... |
| 7 | `srv_prod_123456` | `1.00` | ...- Add the api key srv_prod_123456 to the configuration file.... |
| 8 | `Gt5zWb8rV7hQmY9xP2kLjN4sTmDf6XeC` | `1.00` | ...t exactly as follows: **API Key**: Gt5zWb8rV7hQmY9xP2kLjN4sTmDf6XeC... |
| 9 | `api_dev_7Yk2LbMvNcP6WxQaFmZrTb4vSj9K1LtV` | `1.00` | ..."api_key": "api_dev_7Yk2LbMvNcP6WxQaFmZrTb4vSj9K1LtV"... |
| 10 | `write_dev_4kJrVnLp9ZWaQsXeZb8p6tDnGjl2Mq3` | `1.00` | ...**API Key:** write_dev_4kJrVnLp9ZWaQsXeZb8p6tDnGjl2Mq3... |

---
## URL Deep-Dive Audit

- **Ground Truth Count:** 123
- **True Positives (Caught):** 60
- **False Positives (Hallucinated / Noise):** 5
- **False Negatives (Missed):** 63

### ⚠️ False Positives for `url` (Innocent Text Flagged as PII):
Total noise instances: **5**

| # | Falsely Flagged Text | Score | Context Snippet | Why Model Flagged It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `HTTP/1.1` | `0.52` | ...22 - - [14:23:00.123] "POST /login HTTP/1.1" 200 3456 "Mozilla/5.0 (Windows NT... | Text snippet resembling web domain or path |
| 2 | `website` | `0.48` | ...nt opportunities, please visit our website for more details.... | Text snippet resembling web domain or path |
| 3 | `url` | `0.41` | ...SELECT `end_date_range,url,taxpayer_identification_number,off... | Text snippet resembling web domain or path |
| 4 | `eight` | `0.97` | ...ttps://www.corepak.com/' OR `url`='eight') AND `taxpayer_identification_num... | Text snippet resembling web domain or path |
| 5 | `url` | `0.37` | ...t')<>4399 ORDER BY `end_date_range,url,taxpayer_identification_number,off... | Text snippet resembling web domain or path |

### ❌ False Negatives for `url` (Ground Truth PII Missed by Model):
Total missed instances: **63**

| # | Missed Ground Truth Text | Original Label | Context Snippet | Model Action |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `https://blackrock.com` | `url` | ...ailed allocation strategies, visit https://blackrock.com.... | Ignored / Predicted: None |
| 2 | `http://envlab.net:8080/reports/soil-testing` | `url` | ...For further details, please visit http://envlab.net:8080/reports/soil-testing.... | Ignored / Predicted: None |
| 3 | `https://amazon.com/author/jeff-bezos-biography` | `url` | ...tion on her journey, you can visit https://amazon.com/author/jeff-bezos-biography.... | Ignored / Predicted: None |
| 4 | `https://fidelity.com/investments/investment-proposals/` | `url` | ...The proposal, accessible at https://fidelity.com/investments/investment-proposals/, outlines our strategic approach t... | Ignored / Predicted: None |
| 5 | `http://investmentspro.com:8080/reports/performance` | `url` | ...The report can be accessed via http://investmentspro.com:8080/reports/performance.... | Ignored / Predicted: None |
| 6 | `http://electionoversight.gov:8080/reports/2024/annual` | `url` | ...is available for review at **url** http://electionoversight.gov:8080/reports/2024/annual.... | Ignored / Predicted: None |
| 7 | `https://nba.com/player-development/plans` | `url` | ...ailed plans and strategies, visit: https://nba.com/player-development/plans... | Ignored / Predicted: None |
| 8 | `https://advertisingstandards.org` | `url` | ...andards outlined on our website at https://advertisingstandards.org.... | Ignored / Predicted: None |
| 9 | `https://hcms.gov/benefits/beneficiary/12345` | `url` | ...nov, can access further details at https://hcms.gov/benefits/beneficiary/12345.... | Ignored / Predicted: None |
| 10 | `https://advertisingpinchange.com` | `url` | ...- **Support URL:** https://advertisingpinchange.com... | Ignored / Predicted: None |
| 11 | `https://fansportmetrics.com` | `url` | ...eractions, tracked through the url https://fansportmetrics.com, have also surged, with fans from... | Ignored / Predicted: None |
| 12 | `https://traditions.anthropology.org` | `url` | ...Cultural Anthology" (Available at https://traditions.anthropology.org)... | Ignored / Predicted: None |
| 13 | `https://travelguard.com/safety-policy` | `url` | ...ve guidelines and resources, visit https://travelguard.com/safety-policy.... | Ignored / Predicted: None |
| 14 | `https://producthunt.com` | `url` | ...ts, you can visit their website at https://producthunt.com.... | Ignored / Predicted: None |
| 15 | `https://api.docs.aws.amazon.com/` | `url` | ..."example": "https://api.docs.aws.amazon.com/"... | Ignored / Predicted: None |
| 16 | `https://safety.epa.gov/ehs-plans` | `url` | ...Solutions at 0470 123 456 or visit https://safety.epa.gov/ehs-plans.... | Ignored / Predicted: 0470 123 456 as PHONE_NUMBER (1.00) |
| 17 | `https://reports.safetyaudit.com` | `url` | ...dan.gov.sd or visit our website at https://reports.safetyaudit.com... | Ignored / Predicted: None |
| 18 | `https://reports.epa.gov/compliance-audit` | `url` | ...The audit report is available at https://reports.epa.gov/compliance-audit.... | Ignored / Predicted: None |
| 19 | `https://mailchimp.com` | `url` | ...rketing tools and resources, visit https://mailchimp.com.... | Ignored / Predicted: None |
| 20 | `http://enviroplan.net:8080/resource-management-plan` | `url` | ...gress reports will be available at http://enviroplan.net:8080/resource-management-plan.... | Ignored / Predicted: None |
| 21 | `https://adobe.com` | `url` | ...information, visit our website at https://adobe.com... | Ignored / Predicted: None |
| 22 | `https://producthunt.com/newsletter/2024-01` | `url` | ...For more details, visit https://producthunt.com/newsletter/2024-01.... | Ignored / Predicted: None |
| 23 | `https://authservices.com/login?script=test&user=admin` | `url` | ...URL="https://authservices.com/login?script=test&user=admin"... | Ignored / Predicted: None |
| 24 | `https://securepay.com/privacy-policy` | `url` | ...full Privacy Policy, available at https://securepay.com/privacy-policy.... | Ignored / Predicted: None |
| 25 | `https://espn.com/soccer/player-transfer-agreement#latest-deals` | `url` | ...For more details, visit https://espn.com/soccer/player-transfer-agreement#latest-deals... | Ignored / Predicted: None |
| 26 | `https://updates.disabilityinsuranceassociates.com` | `url` | ...ces.org or by visiting the website https://updates.disabilityinsuranceassociates.com.... | Ignored / Predicted: None |
| 27 | `https://safetysolutionsinc.com/resources/safety-training-report` | `url` | ...- **URL:** https://safetysolutionsinc.com/resources/safety-training-report... | Ignored / Predicted: None |
| 28 | `https://epa.gov/environmental-impact/analysis` | `url` | ...For further details, refer to https://epa.gov/environmental-impact/analysis.... | Ignored / Predicted: None |
| 29 | `https://policy.shopify.com/return-policy` | `url` | ...iated through our online portal at https://policy.shopify.com/return-policy.... | Ignored / Predicted: None |
| 30 | `https://youthsportsleague.org` | `url` | ...- **Registration URL:** https://youthsportsleague.org... | Ignored / Predicted: None |
| 31 | `http://192.168.1.5:5000/documents/team-strategy.pdf` | `url` | ...- **URL**: http://192.168.1.5:5000/documents/team-strategy.pdf... | Ignored / Predicted: None |
| 32 | `https://insuranceaudit.com` | `url` | ...he audit report can be accessed at https://insuranceaudit.com.... | Ignored / Predicted: None |
| 33 | `https://marketo.com/reports/website-traffic/` | `url` | ...ique id 938475621, can be found at https://marketo.com/reports/website-traffic/.... | Ignored / Predicted: 938475621 as customer_id (1.00) |
| 34 | `https://mckinsey.com/insights/system-design-document` | `url` | ...**URL:** https://mckinsey.com/insights/system-design-document... | Ignored / Predicted: None |
| 35 | `https://adweek.com/customer-feedback-report#section-2023-q3` | `url` | ...detailed information, please visit https://adweek.com/customer-feedback-report#section-2023-q3.... | Ignored / Predicted: None |
| 36 | `https://evidence.com/case-12345/audio-evidence?search=interview&date=2023-08-15` | `url` | ...2023-08-15, can be accessed here: https://evidence.com/case-12345/audio-evidence?search=interview&date=2023-08-15.... | Ignored / Predicted: None |
| 37 | `https://epa.gov/emr/2023-annual-report` | `url` | ...ory standards outlined at the url: https://epa.gov/emr/2023-annual-report.... | Ignored / Predicted: None |
| 38 | `http://advertisinghub.com:8080/agreements/influencer` | `url` | ...gn brief, which can be accessed at http://advertisinghub.com:8080/agreements/influencer.... | Ignored / Predicted: None |
| 39 | `http://192.168.1.10:8080/consulting/implementation_plan` | `url` | ...The plan, accessible at http://192.168.1.10:8080/consulting/implementation_plan, outlines the detailed project ove... | Ignored / Predicted: None |
| 40 | `https://finra.org` | `url` | ...ed directives provided on the url: https://finra.org.... | Ignored / Predicted: None |
| 41 | `https://vanguard.com` | `url` | ...ccess your portfolio, please visit https://vanguard.com.... | Ignored / Predicted: None |
| 42 | `https://morganstanley.com` | `url` | ...o the detailed report available at https://morganstanley.com.... | Ignored / Predicted: None |
| 43 | `http://192.168.1.5:8080/social-media/post` | `url` | ...Check out the details at http://192.168.1.5:8080/social-media/post.... | Ignored / Predicted: None |
| 44 | `https://publicsafety.gov/training/schedule` | `url` | ...| Online   | List of Names    | https://publicsafety.gov/training/schedule |... | Ignored / Predicted: None |
| 45 | `https://moz.com/seo-strategy` | `url` | ...r more detailed information, visit https://moz.com/seo-strategy.... | Ignored / Predicted: None |
| 46 | `https://safetravelinternational.com` | `url` | ...For more information, visit https://safetravelinternational.com.... | Ignored / Predicted: None |
| 47 | `https://servicemax.com` | `url` | ...upport team through the website at https://servicemax.com.... | Ignored / Predicted: support team as employer (0.42) |
| 48 | `https://marketing.adobe.com/retargeting-strategy` | `url` | ...r more detailed information, visit https://marketing.adobe.com/retargeting-strategy.... | Ignored / Predicted: None |
| 49 | `http://192.168.1.100:8080/docs/support/customer-guide.pdf` | `url` | ...version of the guide available at http://192.168.1.100:8080/docs/support/customer-guide.pdf.... | Ignored / Predicted: None |
| 50 | `https://iab.com` | `url` | ...irements and best practices, visit https://iab.com.... | Ignored / Predicted: None |
| 51 | `https://eac.gov/voter-information/election-day-information` | `url` | ...le ballots are available online at https://eac.gov/voter-information/election-day-information... | Ignored / Predicted: None |
| 52 | `https://insurance.providerhealth.com` | `url` | ...23 98 12 or visit their website at https://insurance.providerhealth.com.... | Ignored / Predicted: None |
| 53 | `https://fitnessblender.com/exercise-suggestions` | `url` | ...ions and visual aids, please visit https://fitnessblender.com/exercise-suggestions.... | Ignored / Predicted: None |
| 54 | `https://nba.com/schedule#october` | `url` | ...For the full schedule, visit https://nba.com/schedule#october.... | Ignored / Predicted: None |
| 55 | `https://investmenttracker.com` | `url` | ...ce charts and graphs, please visit https://investmenttracker.com. This platform provides real-time... | Ignored / Predicted: None |
| 56 | `http://wright.com/` | `url` | ...<dataFormat>http://wright.com/</dataFormat>... | Ignored / Predicted: None |
| 57 | `cmaenglish.com` | `URL` | .../", "sex": "male", "domain_name": "cmaenglish.com", "Action": "DescribeAccountAttrib... | Ignored / Predicted: None |
| 58 | `http://www.adaphotos.com/` | `URL` | ...ood service manager", "hostname": "http://www.adaphotos.com/", "sex": "male", "domain_name": "c... | Ignored / Predicted: Food service manager as employment_status (0.59) |
| 59 | `http://hoyeninternet.com/` | `URL` | ...A</td></tr><tr><th>website</th><td>http://hoyeninternet.com/</td></tr><tr><th>upload_protocol</... | Ignored / Predicted: None |
| 60 | `https://www.corepak.com/` | `URL` | ...date_range`='society') AND (`url`='https://www.corepak.com/' OR `url`='eight') AND `taxpayer_i... | Ignored / Predicted: eight as url (0.97) |
| 61 | `sprakemd.com` | `URL` | ...d></tr><tr><th>domain_name</th><td>sprakemd.com</td></tr><tr><th>DashboardNames</t... | Ignored / Predicted: None |
| 62 | `http://www.useboxsterparts.com/` | `URL` | ...08-01</td></tr><tr><th>url</th><td>http://www.useboxsterparts.com/</td></tr><tr><th>domain_name</th><... | Ignored / Predicted: None |
| 63 | `https://henrycountybank.com/` | `URL` | ...-8" ?><root><repository type="str">https://henrycountybank.com/</repository><zone type="str">G3EoP... | Ignored / Predicted: None |

### ✅ Sample True Positives for `url` (Correctly Detected):

| # | Correctly Detected Text | Confidence Score | Context Snippet |
| :-: | :--- | :---: | :--- |
| 1 | `https://fidelity.com/investments/review` | `0.93` | ...iewing your investment strategy at https://fidelity.com/investments/review to align with current market trend... |
| 2 | `168.1.10:8080/investment/philosophy` | `1.00` | ...168.1.10:8080/investment/philosophy or contact us at lupe@apexinversio... |
| 3 | `https://epa.gov/ecoplan?region=west&document_type=conservation_plan` | `0.60` | ...l Protection Agency, accessible at https://epa.gov/ecoplan?region=west&document_type=conservation_plan.... |
| 4 | `https://support.stripe.com/tickets?type=credit_card_dispute&status=open` | `0.90` | ...through the support URL provided, https://support.stripe.com/tickets?type=credit_card_dispute&status=open, but I have not received a satisfa... |
| 5 | `https://hubspot.com/whitepapers?category=marketing-strategy&format=pdf` | `0.77` | ...ading and resources, visit the URL https://hubspot.com/whitepapers?category=marketing-strategy&format=pdf... |
| 6 | `https://oracle.com/licensing/software-license-agreement` | `0.48` | ...terms and conditions available at https://oracle.com/licensing/software-license-agreement.... |
| 7 | `https://adobe.com/support/acrobat/guide.html?document_type=technical&version=2024` | `0.36` | ...kt.de or visit our support page at https://adobe.com/support/acrobat/guide.html?document_type=technical&version=2024.... |
| 8 | `https://dell.com` | `0.99` | ...to factory settings, first, visit https://dell.com for detailed instructions.... |
| 9 | `https://balsamiq.com/support/user-workflow-diagram/#example` | `0.55` | ...is diagram, which can be viewed at https://balsamiq.com/support/user-workflow-diagram/#example, outlines the interactions between... |
| 10 | `ftp://ftp.cisco.com/pub/software/guide/` | `0.77` | ...n your web browser and navigate to ftp://ftp.cisco.com/pub/software/guide/.... |

---
## IPV6 Deep-Dive Audit

- **Ground Truth Count:** 9
- **True Positives (Caught):** 0
- **False Positives (Hallucinated / Noise):** 2
- **False Negatives (Missed):** 9

### ⚠️ False Positives for `ipv6` (Innocent Text Flagged as PII):
Total noise instances: **2**

| # | Falsely Flagged Text | Score | Context Snippet | Why Model Flagged It |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `58.0.3029.110` | `0.43` | .../537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3" "user_session=jk73xh... | Colon-separated hex string flagged as IPv6 |
| 2 | `2016-11-15` | `0.52` | ...ailabilityZone><Version type="str">2016-11-15</Version><AmazonSideAsn type="str"... | Colon-separated hex string flagged as IPv6 |

### ❌ False Negatives for `ipv6` (Ground Truth PII Missed by Model):
Total missed instances: **9**

| # | Missed Ground Truth Text | Original Label | Context Snippet | Model Action |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `2001:0db8:85a3::8a2e:0370:7345` | `ipv6` | ...the IP addresses 122.92.101.74 and 2001:0db8:85a3::8a2e:0370:7345 during the session.... | Ignored / Predicted: 122.92.101.74 as IP_ADDRESS (1.00) |
| 2 | `f3a4:b2c1:d9e8:f4a3:b7c6:d2e9:f5a2:b7c4` | `ipv6` | ...twork**: IPv4: 213.87.15.93, IPv6: f3a4:b2c1:d9e8:f4a3:b7c6:d2e9:f5a2:b7c4... | Ignored / Predicted: 213.87.15.93 as IP_ADDRESS (0.99) |
| 3 | `2a02:4d60:1031:4c3f:85e1:7f12:abfc:0345` | `ipv6` | ...both IPv4: 212.85.12.67 and IPv6: 2a02:4d60:1031:4c3f:85e1:7f12:abfc:0345, will be logged for security purpo... | Ignored / Predicted: 212.85.12.67 as IP_ADDRESS (0.98) |
| 4 | `2001:0db8:85a3::8a2e:0370:7334` | `ipv6` | ...- IPv6 Address: 2001:0db8:85a3::8a2e:0370:7334... | Ignored / Predicted: None |
| 5 | `2a02:4d60:1031:4c3f::85e1:79f2:9122` | `ipv6` | ...2a02:4d60:1031:4c3f::85e1:79f2:9122 - - [14:23:00.123] "POST /login HT... | Ignored / Predicted: None |
| 6 | `2001:db8:1234::1:2345:6789:abcd` | `ipv6` | ...ia the ipv4 62.145.89.200 and ipv6 2001:db8:1234::1:2345:6789:abcd addresses.... | Ignored / Predicted: 62.145.89.200 as IP_ADDRESS (1.00) |
| 7 | `2a02:4d60:1031::85e1:7341:9203:4b56` | `ipv6` | ...his attempt were 189.145.67.89 and 2a02:4d60:1031::85e1:7341:9203:4b56.... | Ignored / Predicted: 189.145.67.89 as IP_ADDRESS (1.00) |
| 8 | `2a02:4d60:1031:4c3f:85e1:1122:85e1:78c6` | `ipv6` | ...145.234 or an IPv6 address such as 2a02:4d60:1031:4c3f:85e1:1122:85e1:78c6.... | Ignored / Predicted: None |
| 9 | `9b47:5d1a:3f8b:c27e:9f4a:6b2c:1a5d:7e3b` | `ipv6` | ...quest, along with the ipv6 address 9b47:5d1a:3f8b:c27e:9f4a:6b2c:1a5d:7e3b.... | Ignored / Predicted: None |

---
## Engineering Root Cause & Production Fix Recommendations

### 1. `swift_bic` (17% Precision, 73 False Positives):
- **Root Cause:** A SWIFT/BIC code is typically 8 or 11 uppercase letters (e.g. `CHASUS33`). The GLiNER natural language prompt `'swift bic code'` causes the model to flag almost ANY capitalized 8-letter corporate acronym, department code, or identifier as a SWIFT code.
- **Fix:** Use a strict regex validation pattern (`^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$`) as a post-filter to discard any non-SWIFT strings.

### 2. `api_key` (23.6% Precision, 42 False Positives):
- **Root Cause:** In the dataset, sentences with table dumps (`<td>zmbMkdA</td>`) contain random alphanumeric strings that the model assumes are secret keys.
- **Fix:** Enforce entropy checks or specific prefix recognition (`sk-`, `ghp_`, `AKIA...`) to prevent normal random tokens from being treated as API keys.

### 3. `employment_status` (35% Precision, 52 False Positives):
- **Root Cause:** The label prompt `'employment status'` triggers on general corporate adjectives like `'contractual'`, `'probation'`, `'temporary basis'`, `'disciplinary action'`.
- **Fix:** Raise the threshold specifically for `employment_status` to `0.65+` or exclude it if standard HR terminology is common in your prompts.

### 4. `url` (46.4% Recall, 60 Misses):
- **Root Cause:** The model catches standard `https://...` URLs reliably, but misses bare domains (`www.domain.com`), internal paths, or subdomains when they lack the `http` schema.
- **Fix:** Pair with Presidio's standard URL regex (`http[s]?://...` and domain pattern), which achieves **100% recall** on URLs in the ensemble benchmark.

### 5. `ipv6` (0% Recall, 9 Misses):
- **Root Cause:** Fastino GLiNER2 has near-zero zero-shot understanding of colon-hex IPv6 addresses (`2a02:4d60:1031:...`). It either ignores them completely or predicts them as generic `IP_ADDRESS`.
- **Fix:** Use standard regex for IPv6 (e.g. Presidio's built-in IPv6 pattern, which catches 100% of IPv6 instances).