program menu
  implicit none
  integer :: op, i, n, total

  write(*,*) 'Digite n:'
  read(*,*) n

  total = 0
  do i = 1, n
    total = total + i
  end do
  write(*,'(A,I6)') 'Soma 1..n = ', total

  write(*,*) 'Digite op (1..3):'
  read(*,*) op

  select case (op)
    case (1)
      write(*,*) 'Soma'
    case (2)
      write(*,*) 'Subtracao'
    case (3)
      write(*,*) 'Multiplicacao'
    case default
      write(*,*) 'Invalido'
  end select

end program menu
