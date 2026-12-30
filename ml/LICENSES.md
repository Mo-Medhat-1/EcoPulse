# Data and code used by `ml/`

Checked on 30 Dec 2026 at the pages below. No photo from these datasets is in this repository, only the model
trained on them.

| Source | Used for | License found | Where |
|---|---|---|---|
| Drinking Waste Classification, Arkadiy Serezhkin | PET, HDPE: plastic. Aluminium cans: metal. Glass: other | CC0, Public Domain | https://www.kaggle.com/datasets/arkadiyhacks/drinking-waste-classification |
| TrashNet, Gary Thung and Mindy Yang | plastic, metal; glass, paper, cardboard, trash: other | MIT, "Copyright (c) 2017 Gary Thung". The authors ask for a citation | https://github.com/garythung/trashnet |
| RealWaste, Sam Single, Saeid Iranmanesh, Raad Raad | Plastic, Metal; the other seven folders: other | **Two different statements, see below** | https://doi.org/10.24432/C5SS4G |
| MobileNetV2 0.35 ImageNet weights, Keras Applications | starting point of the model | Apache 2.0 (Keras) | https://keras.io/api/applications/mobilenet/ |
| TensorFlow Lite Micro and ESP-NN, inside esp32 core 3.3.5 | runs the model on the camera | Apache 2.0 | https://github.com/espressif/esp-tflite-micro |

## RealWaste: open question

- The UCI page (dataset 908) says **CC BY 4.0**.
- The `README.md` inside the file UCI serves (`realwaste.zip`) says **CC BY-NC-SA 4.0**: no commercial use, and
  adapted material must be shared under the same license.

For a non-commercial university project with the citation below, both readings allow the training done here.
Before any commercial use of the model, ask the authors which one applies, or train again without RealWaste
(leave its folder out and run the same commands).

## Citations

- Serezhkin, A. *Drinking Waste Classification* [Dataset]. Kaggle. It includes photos from TrashNet; the repeats are removed.
- Thung, G. and Yang, M. *TrashNet* [Dataset]. https://github.com/garythung/trashnet
- Single, S., Iranmanesh, S. and Raad, R. (2023). *RealWaste* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5SS4G
- Single, S., Iranmanesh, S. and Raad, R. (2023). RealWaste: A Novel Real-Life Data Set for Landfill Waste Classification Using Deep Learning. *Information* 14(12), 633. https://www.mdpi.com/2078-2489/14/12/633
- Sandler, M. et al. (2018). MobileNetV2: Inverted Residuals and Linear Bottlenecks. CVPR.
