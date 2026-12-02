program calculadora
  implicit none
  real :: a, b, r
  integer :: op

  write(*,*) '1=soma 2=sub 3=mult 4=div 5=pot'
  write(*,*) 'Digite a operacao e dois numeros:'
  read(*,*) op
  read(*,*) a, b

  if (op == 1) then
    r = a + b
  else if (op == 2) then
    r = a - b
  else if (op == 3) then
    r = a * b
  else if (op == 4) then
    r = a / b
  else if (op == 5) then
    r = a ** b
  else
    r = 0.0
  end if

  write(*,'(A,F10.4)') 'Resultado = ', r
end program calculadora
