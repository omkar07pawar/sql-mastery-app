CREATE DATABASE IF NOT EXISTS sql_mastery;
USE sql_mastery;

CREATE TABLE IF NOT EXISTS departments (
  department_id INT PRIMARY KEY,
  department_name VARCHAR(50) NOT NULL
);
CREATE TABLE IF NOT EXISTS employees (
  employee_id INT PRIMARY KEY,
  employee_name VARCHAR(50) NOT NULL,
  salary INT NOT NULL,
  department_id INT,
  FOREIGN KEY (department_id) REFERENCES departments(department_id)
);
CREATE TABLE IF NOT EXISTS customers (
  customer_id INT PRIMARY KEY,
  customer_name VARCHAR(50) NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
  order_id INT PRIMARY KEY,
  customer_id INT NOT NULL,
  amount INT NOT NULL,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

INSERT IGNORE INTO departments VALUES (1,'Analytics'),(2,'Operations');
INSERT IGNORE INTO employees VALUES
(101,'Rahul',35000,1),(102,'Priya',45000,1),(103,'Amit',30000,2),(104,'Neha',38000,2);
INSERT IGNORE INTO customers VALUES (1,'Aarav'),(2,'Diya'),(3,'Karan');
INSERT IGNORE INTO orders VALUES (501,1,700),(502,1,500),(503,2,800);
