import pytest
from unittest.mock import Mock

from notification_engine import (
    NotificationEngine,
    WalletRepository,
    SMSGatewayClient
)


def test_valid_phone_number():
    mock_repo = Mock(spec=WalletRepository)
    mock_primary = Mock(spec=SMSGatewayClient)

    mock_repo.get_status.return_value = None
    mock_primary.send_sms.return_value = True

    engine = NotificationEngine(
        repo=mock_repo,
        primary_gateway=mock_primary
    )

    result = engine.dispatch(
        msg_id="MSG001",
        phone="+250780000000",
        message="Your payment was successful"
    )

    assert result == "SENT_PRIMARY"


@pytest.mark.parametrize(
    "invalid_phone",
    [
        "0780000000",         
        "+00012",              
        "250780000000",        
        "+25078ABC",          
        "+1234567890123456",   
        ""                     
    ]
)
def test_invalid_phone_does_not_query_repository(invalid_phone):
    mock_repo = Mock(spec=WalletRepository)
    mock_primary = Mock(spec=SMSGatewayClient)

    engine = NotificationEngine(
        repo=mock_repo,
        primary_gateway=mock_primary
    )

    with pytest.raises(
        ValueError,
        match="Invalid E.164 phone number format"
    ):
        engine.dispatch(
            msg_id="MSG002",
            phone=invalid_phone,
            message="Your payment was successful"
        )

    mock_repo.get_status.assert_not_called()
    mock_primary.send_sms.assert_not_called()

def test_already_sent_message_is_not_sent_again():
    mock_repo = Mock(spec=WalletRepository)
    mock_primary = Mock(spec=SMSGatewayClient)

    mock_repo.get_status.return_value = "SENT"

    engine = NotificationEngine(
        repo=mock_repo,
        primary_gateway=mock_primary
    )

    result = engine.dispatch(
        msg_id="MSG003",
        phone="+250780000000",
        message="Your payment was successful"
    )

    assert result == "ALREADY_SENT"

    mock_repo.get_status.assert_called_once_with("MSG003")
    mock_primary.send_sms.assert_not_called()
    mock_repo.save_status.assert_not_called()

def test_primary_gateway_retries_after_first_failure():
    mock_repo = Mock(spec=WalletRepository)
    mock_primary = Mock(spec=SMSGatewayClient)

    mock_repo.get_status.return_value = None

    mock_primary.send_sms.side_effect = [
        False,
        True
    ]

    engine = NotificationEngine(
        repo=mock_repo,
        primary_gateway=mock_primary
    )

    result = engine.dispatch(
        msg_id="MSG004",
        phone="+250780000000",
        message="Your payment was successful"
    )

    assert result == "SENT_PRIMARY"

    assert mock_primary.send_sms.call_count == 2

    mock_repo.save_status.assert_called_once_with(
        "MSG004",
        "+250780000000",
        "SENT"
    )

def test_backup_gateway_used_when_primary_fails_twice():
    mock_repo = Mock(spec=WalletRepository)
    mock_primary = Mock(spec=SMSGatewayClient)
    mock_backup = Mock(spec=SMSGatewayClient)

    mock_repo.get_status.return_value = None

    mock_primary.send_sms.side_effect = [
        False,
        False
    ]

    mock_backup.send_sms.return_value = True

    engine = NotificationEngine(
        repo=mock_repo,
        primary_gateway=mock_primary,
        backup_gateway=mock_backup
    )

    result = engine.dispatch(
        msg_id="MSG005",
        phone="+250780000000",
        message="Your payment was successful"
    )

    assert result == "SENT_BACKUP"

    assert mock_primary.send_sms.call_count == 2

    mock_backup.send_sms.assert_called_once_with(
        "+250780000000",
        "Your payment was successful"
    )

    mock_repo.save_status.assert_called_once_with(
        "MSG005",
        "+250780000000",
        "SENT_BACKUP"
    )

def test_complete_failure_saves_failed_status():
    mock_repo = Mock(spec=WalletRepository)
    mock_primary = Mock(spec=SMSGatewayClient)
    mock_backup = Mock(spec=SMSGatewayClient)

    mock_repo.get_status.return_value = None

    mock_primary.send_sms.side_effect = [
        False,
        False
    ]

    mock_backup.send_sms.return_value = False

    engine = NotificationEngine(
        repo=mock_repo,
        primary_gateway=mock_primary,
        backup_gateway=mock_backup
    )

    with pytest.raises(
        RuntimeError,
        match="All gateways failed to deliver message"
    ):
        engine.dispatch(
            msg_id="MSG006",
            phone="+250780000000",
            message="Your payment was successful"
        )

    assert mock_primary.send_sms.call_count == 2
    assert mock_backup.send_sms.call_count == 1

    mock_repo.save_status.assert_called_once_with(
        "MSG006",
        "+250780000000",
        "FAILED"
    )

def test_wallet_repository_interface_methods():
    repository = WalletRepository()

    with pytest.raises(NotImplementedError):
        repository.get_status("MSG100")

    with pytest.raises(NotImplementedError):
        repository.save_status(
            "MSG100",
            "+250780000000",
            "SENT"
        )


def test_sms_gateway_interface_method():
    gateway = SMSGatewayClient()

    with pytest.raises(NotImplementedError):
        gateway.send_sms(
            "+250780000000",
            "Test message"
        )