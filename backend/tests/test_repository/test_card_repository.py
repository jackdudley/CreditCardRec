import pytest, psycopg, os
from unittest.mock import Mock, patch
from datetime import date, datetime
from dotenv import load_dotenv
from src.model.enums import CardType, RewardStructure, SpendingCategoryType, CapPeriod
from src.repository.card_repository import CardRepository
from src.repository.bank_repository import BankRepository
from src.model.card import Bank, Card, CardSpendingCategory

load_dotenv()

class TestCardRepository():

    @pytest.fixture
    def test_db_connection(self):
        """Create a test database connection"""
        conn = psycopg.connect(os.getenv("TEST_DB_URL"))
        yield conn
        conn.close()

    @pytest.fixture
    def card_repo(self):
        return CardRepository(os.getenv("TEST_DB_URL"))
    

    @pytest.fixture
    def model_card(self):
        return Card(
        name='Chase Sapphire Preferred',
        bank_id=1,
        card_type=CardType.GENERAL,
        annual_fee=95,
        foreign_transaction_fee=0.0,
        reward_structure=RewardStructure.POINTS,
        sub_max_value=60000,
        sub_min_spend=4000,
        sub_months=3,
        sub_description='60,000 points after $4,000 spend in 3 months',
        last_verified=date(2026, 12, 6),
        spending_categories=[
            CardSpendingCategory(category=SpendingCategoryType.DINING, rate=3.0),
            CardSpendingCategory(category=SpendingCategoryType.ROTATING, rate=5.0, cap=1500, cap_period=CapPeriod.QUARTERLY),
            CardSpendingCategory(category=SpendingCategoryType.PORTAL_HOTELS_CAR_RENTALS, rate=10.0),
        ],
    )
    
    
    @pytest.fixture()
    def clean_db(self, test_db_connection):
        """Clean database before each test"""
        with test_db_connection.cursor() as cur:
            cur.execute("TRUNCATE users, banks, credit_cards, card_spending_category, authorized_user_info, user_spending_category RESTART IDENTITY CASCADE")
        test_db_connection.commit()
        yield test_db_connection

    @pytest.fixture
    def db_with_bank(self):
        bank_repo = BankRepository(database_url=os.getenv("TEST_DB_URL"))
        bank: Bank = Bank(
            name="Chase",
            relationship_bank=True,
            reports_under_eighteen=False
        )

        bank_repo.create_bank(bank)

    def test_create_card(self, card_repo, clean_db, db_with_bank, model_card):    
        #Act
        card = card_repo.create_card(model_card)
        
        #Assert
        assert card is not None
        assert isinstance(card, Card)
        
        assert card.id is not None
        assert isinstance(card.id, int)
        assert card.id > 0
        
        assert card.name == model_card.name
        assert card.bank_id == model_card.bank_id
        assert card.card_type == model_card.card_type
        assert card.annual_fee == model_card.annual_fee
        assert card.foreign_transaction_fee == model_card.foreign_transaction_fee
        assert card.reward_structure == model_card.reward_structure
        
        assert card.created_at is not None
        assert isinstance(card.created_at, datetime)
        
        assert card.sub_max_value == 60000
        assert card.sub_min_spend == 4000
        assert card.sub_months == 3
        assert card.sub_description == model_card.sub_description
        assert card.last_verified == date(2026, 12, 6)

        by_cat = {c.category: c for c in card.spending_categories}
        assert set(by_cat) == {c.category for c in model_card.spending_categories}
        assert by_cat[SpendingCategoryType.ROTATING].rate == 5.0
        assert by_cat[SpendingCategoryType.ROTATING].cap == 1500
        assert by_cat[SpendingCategoryType.ROTATING].cap_period == CapPeriod.QUARTERLY
        assert by_cat[SpendingCategoryType.PORTAL_HOTELS_CAR_RENTALS].rate == 10.0

    def test_get_card_by_id_success(self, card_repo, clean_db, db_with_bank, model_card):
        """Test successfully retrieving a card by ID"""
        # Arrange
        created_card = card_repo.create_card(model_card)
        
        # Act
        result = card_repo.get_card_by_id(created_card.id)
        
        # Assert
        assert result is not None
        assert isinstance(result, Card)
        assert result.id == created_card.id
        assert result.name == created_card.name
        assert result.spending_categories == created_card.spending_categories
        assert result.bank_id == created_card.bank_id
        assert result.card_type == created_card.card_type
        assert result.annual_fee == created_card.annual_fee
        assert result.foreign_transaction_fee == created_card.foreign_transaction_fee
        assert result.reward_structure == created_card.reward_structure
        assert result.created_at == created_card.created_at
    
    def test_get_card_by_id_not_found(self, card_repo, clean_db):
        """Test retrieving a card that doesn't exist"""
        # Arrange
        non_existent_id = 99999
        
        # Act
        result = card_repo.get_card_by_id(non_existent_id)
        
        # Assert
        assert result is None
    
    def test_get_card_by_id_with_none_values(self, card_repo, clean_db, db_with_bank):
        """Test retrieving a card with optional None values"""
        # Arrange
        minimal_card = Card(
            name="Basic Card",
            bank_id=1,
            card_type=CardType.GENERAL,
            annual_fee=0,
            foreign_transaction_fee=0.0,
            reward_structure=RewardStructure.CASHBACK,
        )
        created_card = card_repo.create_card(minimal_card)
        
        # Act
        result = card_repo.get_card_by_id(created_card.id)
        
        # Assert
        assert result is not None
        assert result.id == created_card.id
        assert result.name == "Basic Card"
        assert result.foreign_transaction_fee == 0.0
        assert result.annual_fee == 0

    def test_update_card_success(self, card_repo, clean_db, db_with_bank, model_card):
        """Test successfully updating a card"""
        # Arrange
        created_card = card_repo.create_card(model_card)
        
        # Modify the card
        created_card.name = "Updated Card Name"
        created_card.annual_fee = 150
        created_card.spending_categories = [CardSpendingCategory(category=SpendingCategoryType.TRAVEL, rate=2.0)]
        
        # Act
        result = card_repo.update_card(created_card)
        
        # Assert
        assert result is not None
        assert isinstance(result, Card)
        assert result.id == created_card.id
        assert result.name == "Updated Card Name"
        assert result.annual_fee == 150
        assert result.created_at == created_card.created_at
        assert result.spending_categories == created_card.spending_categories

    def test_update_card_not_found(self, card_repo, clean_db):
        """Test updating a card that doesn't exist"""
        # Arrange
        non_existent_card = Card(
            id=99999,
            name="Non-existent Card",
            bank_id=1,
            card_type=CardType.GENERAL,
            annual_fee=100,
            reward_structure=RewardStructure.POINTS
        )
        
        # Act
        result = card_repo.update_card(non_existent_card)
        
        # Assert
        assert result is None

    def test_delete_card_success(self, card_repo, clean_db, db_with_bank, model_card):
        """Test successfully deleting a card"""
        # Arrange
        created_card = card_repo.create_card(model_card)
        
        # Act
        result = card_repo.delete_card(created_card.id)
        
        # Assert
        assert result is True
        
        # Verify card is deleted
        deleted_card = card_repo.get_card_by_id(created_card.id)
        assert deleted_card is None

    def test_delete_card_not_found(self, card_repo, clean_db):
        """Test deleting a card that doesn't exist"""
        # Arrange
        non_existent_id = 99999
        
        # Act
        result = card_repo.delete_card(non_existent_id)
        
        # Assert
        assert result is False

    def test_get_cards_by_bank_success(self, card_repo, clean_db, db_with_bank):
        """Test getting cards by bank ID"""
        # Arrange
        card1 = Card(
            name="Bank Card 1",
            bank_id=1,
            card_type=CardType.GENERAL,
            annual_fee=50,
            reward_structure=RewardStructure.POINTS
        )
        card2 = Card(
            name="Bank Card 2",
            bank_id=1,
            card_type=CardType.GENERAL,
            annual_fee=100,
            reward_structure=RewardStructure.CASHBACK
        )
        
        card_repo.create_card(card1)
        card_repo.create_card(card2)
        
        # Act
        result = card_repo.get_cards_by_bank(1)
        
        # Assert
        assert len(result) == 2
        assert all(isinstance(card, Card) for card in result)
        assert all(card.bank_id == 1 for card in result)
        # Should be ordered by name
        assert result[0].name == "Bank Card 1"
        assert result[1].name == "Bank Card 2"

    def test_get_cards_by_bank_no_cards(self, card_repo, clean_db):
        """Test getting cards for bank with no cards"""
        # Act
        result = card_repo.get_cards_by_bank(999)
        
        # Assert
        assert result == []

    def test_get_all_cards_success(self, card_repo, clean_db, db_with_bank):
        """Test getting all cards without pagination"""
        # Arrange
        card1 = Card(
            name="Card 1",
            bank_id=1,
            card_type=CardType.GENERAL,
            annual_fee=0,
            reward_structure=RewardStructure.CASHBACK
        )
        card2 = Card(
            name="Card 2",
            bank_id=1,
            card_type=CardType.GENERAL,
            annual_fee=95,
            reward_structure=RewardStructure.POINTS
        )
        
        created_card1 = card_repo.create_card(card1)
        created_card2 = card_repo.create_card(card2)
        
        # Act
        result = card_repo.get_all_cards()
        
        # Assert
        assert len(result) == 2
        assert all(isinstance(card, Card) for card in result)
        # Should be ordered by created_at DESC (most recent first)
        assert result[0].id == created_card2.id
        assert result[1].id == created_card1.id

    def test_get_all_cards_with_limit(self, card_repo, clean_db, db_with_bank):
        """Test getting all cards with limit"""
        # Arrange
        for i in range(5):
            card = Card(
                name=f"Card {i}",
                bank_id=1,
                card_type=CardType.GENERAL,
                annual_fee=0,
                reward_structure=RewardStructure.CASHBACK
            )
            card_repo.create_card(card)
        
        # Act
        result = card_repo.get_all_cards(limit=3)
        
        # Assert
        assert len(result) == 3

    def test_get_all_cards_with_offset(self, card_repo, clean_db, db_with_bank):
        """Test getting all cards with offset"""
        # Arrange
        for i in range(5):
            card = Card(
                name=f"Card {i}",
                bank_id=1,
                card_type=CardType.GENERAL,
                annual_fee=0,
                reward_structure=RewardStructure.CASHBACK
            )
            card_repo.create_card(card)
        
        # Act
        result = card_repo.get_all_cards(limit=2, offset=2)
        
        # Assert
        assert len(result) == 2

    def test_get_all_cards_no_cards(self, card_repo, clean_db):
        """Test getting all cards when none exist"""
        # Act
        result = card_repo.get_all_cards()
        
        # Assert
        assert result == []
