from sqlalchemy import text
from database.connection import engine, SessionLocal, Base
from database.models import Company, User, Product, ProductStructure, Submission, ActivityData
from services.auth_service import AuthService
from datetime import datetime, timedelta

def sync_schema():
    """
    [스키마 동기화]
    누락된 컬럼들을 추가하고 테이블을 최신화함.
    """
    print("Checking schema synchronization...")
    with engine.connect() as conn:
        # 1. submissions 테이블 컬럼 확인
        sub_columns = {col[0] for col in conn.execute(text("SHOW COLUMNS FROM submissions")).fetchall()}
        
        if "company_id" not in sub_columns:
            print("Adding 'company_id' column to 'submissions'...")
            conn.execute(text("ALTER TABLE submissions ADD COLUMN company_id INT"))
            conn.execute(text("ALTER TABLE submissions ADD CONSTRAINT fk_sub_company FOREIGN KEY (company_id) REFERENCES companies(company_id)"))
        
        if "product_id" not in sub_columns:
            print("Adding 'product_id' column to 'submissions'...")
            conn.execute(text("ALTER TABLE submissions ADD COLUMN product_id INT"))
            conn.execute(text("ALTER TABLE submissions ADD CONSTRAINT fk_sub_product FOREIGN KEY (product_id) REFERENCES products(product_id)"))

        if "deadline" not in sub_columns:
            conn.execute(text("ALTER TABLE submissions ADD COLUMN deadline DATETIME"))
        
        if "is_proxy" not in sub_columns:
            conn.execute(text("ALTER TABLE submissions ADD COLUMN is_proxy BOOLEAN DEFAULT FALSE"))

        if "reporting_month" not in sub_columns:
            print("Adding 'reporting_month' column to 'submissions'...")
            conn.execute(text("ALTER TABLE submissions ADD COLUMN reporting_month VARCHAR(7) NOT NULL DEFAULT '2024-05'"))

        if "rfi_reason" not in sub_columns:
            print("Adding 'rfi_reason' column to 'submissions'...")
            conn.execute(text("ALTER TABLE submissions ADD COLUMN rfi_reason TEXT"))

        if "factor_snapshot" not in sub_columns:
            print("Adding 'factor_snapshot' column to 'submissions'...")
            conn.execute(text("ALTER TABLE submissions ADD COLUMN factor_snapshot JSON"))

        # 2. activity_data 테이블 컬럼 확인
        act_columns = {col[0] for col in conn.execute(text("SHOW COLUMNS FROM activity_data")).fetchall()}
        if "raw_input_data" not in act_columns:
            conn.execute(text("ALTER TABLE activity_data ADD COLUMN raw_input_data FLOAT"))
        if "total_power" not in act_columns:
            conn.execute(text("ALTER TABLE activity_data ADD COLUMN total_power FLOAT"))
            
        conn.commit()
    
    # 신규 테이블 생성 (products, product_structures, audit_trail 등)
    Base.metadata.create_all(bind=engine)
    print("Schema sync completed.")

def seed_data():
    """
    [더미데이터 시딩]
    기획서 명세에 따른 초기 테스트 데이터 적재.
    """
    db = SessionLocal()
    try:
        # 1. 기업 데이터 (Companies)
        lges = db.query(Company).filter(Company.company_name == "LG Energy Solution").first()
        if not lges:
            lges = Company(company_name="LG Energy Solution", tier_level=0)
            cpack = Company(company_name="C-Pack", tier_level=1)
            alpha = Company(company_name="Alpha Metal", tier_level=2)
            carbon = Company(company_name="Carbon Tech", tier_level=2)
            db.add_all([lges, cpack, alpha, carbon])
            db.flush()
        else:
            cpack = db.query(Company).filter(Company.company_name == "C-Pack").first()
            alpha = db.query(Company).filter(Company.company_name == "Alpha Metal").first()
            carbon = db.query(Company).filter(Company.company_name == "Carbon Tech").first()

        # 2. 사용자 데이터 (Users)
        if not db.query(User).filter(User.email == "admin@lges.com").first():
            hashed_pw = AuthService.get_password_hash("password123")
            db.add_all([
                User(email="admin@lges.com", hashed_password=hashed_pw, company_id=lges.company_id, is_active=True),
                User(email="user@cpack.com", hashed_password=hashed_pw, company_id=cpack.company_id, is_active=True),
                User(email="user@alphametal.com", hashed_password=hashed_pw, company_id=alpha.company_id, is_active=True),
                User(email="user@carbontech.com", hashed_password=hashed_pw, company_id=carbon.company_id, is_active=True)
            ])

        # 3. 제품 데이터 (Products)
        p_pack = db.query(Product).filter(Product.product_name == "Battery Pack").first()
        if not p_pack:
            p_pack = Product(product_name="Battery Pack", company_id=cpack.company_id)
            p_panel = Product(product_name="Aluminum Panel", company_id=alpha.company_id)
            p_anode = Product(product_name="Anode", company_id=carbon.company_id)
            db.add_all([p_pack, p_panel, p_anode])
            db.flush()
        else:
            p_panel = db.query(Product).filter(Product.product_name == "Aluminum Panel").first()
            p_anode = db.query(Product).filter(Product.product_name == "Anode").first()

        # 4. BOM 구조 (ProductStructure)
        if not db.query(ProductStructure).filter(ProductStructure.parent_product_id == p_pack.product_id).first():
            db.add_all([
                ProductStructure(parent_product_id=p_pack.product_id, child_product_id=p_panel.product_id, quantity=5.0),
                ProductStructure(parent_product_id=p_pack.product_id, child_product_id=p_anode.product_id, quantity=10.0)
            ])

        # 5. 제출 데이터 (Submissions)
        if not db.query(Submission).filter(Submission.sub_id == 1).first():
            # 알파메탈 (Tier 2)
            sub1 = Submission(
                sub_id=1, company_id=alpha.company_id, product_id=p_panel.product_id,
                workflow_status="ACCEPTED", total_tco2eq=2.5, deadline=datetime.utcnow() + timedelta(days=30)
            )
            # 카본테크 (Tier 2)
            sub2 = Submission(
                sub_id=2, company_id=carbon.company_id, product_id=p_anode.product_id,
                workflow_status="ACCEPTED", total_tco2eq=1.8, deadline=datetime.utcnow() + timedelta(days=30)
            )
            # C-Pack (Tier 1) - 상위 제품
            sub3 = Submission(
                sub_id=3, company_id=cpack.company_id, product_id=p_pack.product_id,
                workflow_status="SUBMITTED", total_tco2eq=10.0, deadline=datetime.utcnow() + timedelta(days=30)
            )
            db.add_all([sub1, sub2, sub3])
            db.flush()

            # 활동 데이터 추가
            db.add_all([
                ActivityData(sub_id=1, raw_input="Aluminum Ingot", normalized_material="Aluminum Sheet", raw_input_data=100.0, total_power=50.0),
                ActivityData(sub_id=2, raw_input="Natural Graphite", normalized_material="Anode Material", raw_input_data=200.0, total_power=80.0),
                ActivityData(sub_id=3, raw_input="Cell Assembly", normalized_material="Battery Cell", raw_input_data=1.0, total_power=500.0)
            ])

        db.commit()
        print("Data seeding completed.")
    except Exception as e:
        db.rollback()
        print(f"Error during seeding: {e}")
    finally:
        db.close()

def report_status():
    """테이블별 Row 수 조회"""
    db = SessionLocal()
    try:
        print("\n--- Seeding Result Report ---")
        for table in [Company, User, Product, ProductStructure, Submission, ActivityData]:
            count = db.query(table).count()
            print(f"{table.__tablename__:<20}: {count} rows")
    finally:
        db.close()

if __name__ == "__main__":
    sync_schema()
    seed_data()
    report_status()
