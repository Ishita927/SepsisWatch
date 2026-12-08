import torch
import torch.nn as nn


class SepsisLSTM_TrendAware(nn.Module):
    def __init__(
        self,
        dynamic_input_size=21,
        static_input_size=2,
        lstm_hidden_size=32,
        static_hidden_size=16,
        fusion_hidden_size=32,
        dropout=0.3,
    ):
        super().__init__()

        self.lstm = nn.LSTM(
            input_size=dynamic_input_size,
            hidden_size=lstm_hidden_size,
            num_layers=1,
            batch_first=True,
        )

        self.static_fc = nn.Sequential(
            nn.Linear(static_input_size, static_hidden_size),
            nn.ReLU(),
            nn.Dropout(dropout),
        )

        self.classifier = nn.Sequential(
            nn.Linear(lstm_hidden_size + static_hidden_size, fusion_hidden_size),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(fusion_hidden_size, 1),
        )

    def forward(self, dynamic_x, static_x):
        # dynamic_x: [batch, 24, 21], static_x: [batch, 2]
        _, (hidden, _) = self.lstm(dynamic_x)
        dynamic_repr = hidden[-1]
        static_repr = self.static_fc(static_x)
        combined = torch.cat([dynamic_repr, static_repr], dim=1)
        logits = self.classifier(combined)
        return logits.squeeze(1)